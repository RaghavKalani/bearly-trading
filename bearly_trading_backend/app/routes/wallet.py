import hashlib
import json
import logging
import os
from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import auth, crud, database, models, payment_service, schemas

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/wallet", tags=["Wallet"])
MAX_PAYMENT_PAISE = 10_000_000


def _payment_response(payment, key_id, mode):
    return {
        "payment_id": payment.id,
        "order_id": payment.gateway_order_id,
        "amount": payment.amount_paise,
        "currency": payment.currency,
        "key_id": key_id,
        "mode": mode,
        "status": payment.status,
    }


def _credit_verified_payment(db, payment, gateway_payment_id):
    reference = f"razorpay:{payment.gateway_order_id}"
    existing_transaction = db.query(models.WalletTransaction).filter_by(
        reference=reference
    ).first()
    if existing_transaction:
        if payment.gateway_payment_id not in (None, gateway_payment_id):
            raise HTTPException(status_code=409, detail="Payment order was already credited by another payment.")
        payment.gateway_payment_id = gateway_payment_id
        payment.status = "captured"
        payment.confirmed_at = payment.confirmed_at or datetime.utcnow()
        wallet = db.query(models.Wallet).filter_by(user_id=payment.user_id).first()
        return {
            "credited": True,
            "idempotent": True,
            "available_cash": wallet.available_cash if wallet else existing_transaction.balance_after,
        }

    if payment.status == "captured":
        if payment.gateway_payment_id != gateway_payment_id:
            raise HTTPException(status_code=409, detail="Payment order is already associated with another payment.")
        wallet = db.query(models.Wallet).filter_by(user_id=payment.user_id).first()
        return {
            "credited": True,
            "idempotent": True,
            "available_cash": wallet.available_cash if wallet else None,
        }

    user = db.query(models.User).filter_by(id=payment.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Payment user no longer exists.")
    wallet = db.query(models.Wallet).filter_by(user_id=payment.user_id).first()
    if not wallet:
        wallet = crud.initialize_user(db, user)

    amount = payment.amount_paise / 100
    wallet.available_cash = round(wallet.available_cash + amount, 2)
    wallet.total_added = round(wallet.total_added + amount, 2)
    db.add(models.WalletTransaction(
        user_id=payment.user_id,
        amount=amount,
        transaction_type="payment_credit",
        balance_after=wallet.available_cash,
        reference=reference,
    ))
    payment.gateway_payment_id = gateway_payment_id
    payment.status = "captured"
    payment.failure_reason = None
    payment.confirmed_at = datetime.utcnow()
    crud.snapshot_portfolio(db, payment.user_id)
    crud.evaluate_achievements(db, payment.user_id)
    return {
        "credited": True,
        "idempotent": False,
        "available_cash": wallet.available_cash,
    }


@router.get("/me")
def get_my_wallet(
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return crud.get_wallet(db, user.id)


@router.post("/me/topups")
def top_up_my_wallet_disabled(
    body: schemas.TopUpCreate,
    user: models.User = Depends(auth.get_current_user),
):
    raise HTTPException(
        status_code=410,
        detail="Direct wallet top-ups are disabled. Use the verified payment checkout.",
    )


@router.get("/me/transactions")
def get_my_transactions(
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return crud.get_wallet_transactions(db, user.id)


@router.get("/me/payments")
def get_my_payments(
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return _get_payments(user.id, db)


@router.post("/me/payments/order")
def create_my_payment_order(
    body: schemas.PaymentOrderCreate,
    idempotency_key: str = Header(None, alias="Idempotency-Key"),
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return create_payment_order(
        user.id,
        body,
        idempotency_key,
        user=user,
        db=db,
    )


@router.post("/me/payments/verify")
def verify_my_payment(
    body: schemas.PaymentVerify,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return verify_payment(user.id, body, user=user, db=db)


@router.post("/me/payments/cancel")
def cancel_my_payment(
    body: schemas.PaymentCancel,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return cancel_payment(user.id, body, user=user, db=db)


@router.get("/{user_id}")
def get_wallet(
    user_id: int,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    user_id = auth.verify_user_ownership(user_id, user)
    return crud.get_wallet(db, user_id)


@router.get("/{user_id}/transactions")
def get_transactions(
    user_id: int,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    user_id = auth.verify_user_ownership(user_id, user)
    return crud.get_wallet_transactions(db, user_id)


@router.get("/{user_id}/payments")
def get_payments(
    user_id: int,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    user_id = auth.verify_user_ownership(user_id, user)
    return _get_payments(user_id, db)


def _get_payments(user_id: int, db: Session):
    payments = (
        db.query(models.WalletPayment)
        .filter_by(user_id=user_id)
        .order_by(models.WalletPayment.created_at.desc())
        .all()
    )
    return [
        {
            "id": payment.id,
            "order_id": payment.gateway_order_id,
            "payment_id": payment.gateway_payment_id,
            "amount": payment.amount_paise / 100,
            "currency": payment.currency,
            "status": payment.status,
            "failure_reason": payment.failure_reason,
            "created_at": payment.created_at.isoformat(),
            "confirmed_at": payment.confirmed_at.isoformat() if payment.confirmed_at else None,
        }
        for payment in payments
    ]


@router.post("/{user_id}/payments/order")
def create_payment_order(
    user_id: int,
    body: schemas.PaymentOrderCreate,
    idempotency_key: str = Header(None, alias="Idempotency-Key"),
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    user_id = auth.verify_user_ownership(user_id, user)
    if not idempotency_key or not 8 <= len(idempotency_key) <= 128:
        raise HTTPException(status_code=400, detail="A unique Idempotency-Key header is required.")
    amount_paise = int(body.amount * 100)
    if amount_paise < 100 or amount_paise > MAX_PAYMENT_PAISE:
        raise HTTPException(status_code=400, detail="Payment amount must be between ₹1 and ₹100,000.")

    mode, key_id, key_secret = payment_service.get_razorpay_credentials()
    user = db.query(models.User).filter_by(id=user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    existing = db.query(models.WalletPayment).filter_by(
        user_id=user_id, idempotency_key=idempotency_key
    ).first()
    if existing:
        if existing.amount_paise != amount_paise:
            raise HTTPException(status_code=409, detail="Idempotency key was already used for a different amount.")
        if existing.gateway_order_id:
            return _payment_response(existing, key_id, mode)
        raise HTTPException(status_code=409, detail="This payment request is already being processed.")

    payment = models.WalletPayment(
        user_id=user_id,
        amount_paise=amount_paise,
        currency="INR",
        status="creating",
        idempotency_key=idempotency_key,
    )
    db.add(payment)
    try:
        db.commit()
        db.refresh(payment)
    except IntegrityError:
        db.rollback()
        existing = db.query(models.WalletPayment).filter_by(
            user_id=user_id, idempotency_key=idempotency_key
        ).first()
        if existing and existing.gateway_order_id and existing.amount_paise == amount_paise:
            return _payment_response(existing, key_id, mode)
        raise HTTPException(status_code=409, detail="This payment request is already being processed.")

    try:
        order = payment_service.create_order(
            key_id,
            key_secret,
            amount_paise,
            f"bt-{payment.id}",
            user_id,
            payment.id,
        )
    except HTTPException as error:
        payment.status = "order_failed"
        payment.failure_reason = error.detail
        db.commit()
        raise

    payment.gateway_order_id = order["id"]
    payment.status = "created"
    db.commit()
    db.refresh(payment)
    return _payment_response(payment, key_id, mode)


@router.post("/{user_id}/payments/verify")
def verify_payment(
    user_id: int,
    body: schemas.PaymentVerify,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    user_id = auth.verify_user_ownership(user_id, user)
    payment = db.query(models.WalletPayment).filter_by(
        user_id=user_id, gateway_order_id=body.order_id
    ).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment order not found for this user.")

    mode, key_id, key_secret = payment_service.get_razorpay_credentials()
    if not payment_service.verify_checkout_signature(
        body.order_id, body.payment_id, body.signature, key_secret
    ):
        raise HTTPException(status_code=400, detail="Payment signature verification failed.")

    provider_payment = payment_service.fetch_payment(key_id, key_secret, body.payment_id)
    if (
        provider_payment.get("id") != body.payment_id
        or provider_payment.get("order_id") != payment.gateway_order_id
        or provider_payment.get("amount") != payment.amount_paise
        or provider_payment.get("currency") != payment.currency
    ):
        raise HTTPException(status_code=400, detail="Payment details do not match the stored order.")

    provider_status = provider_payment.get("status")
    if provider_status == "captured":
        result = _credit_verified_payment(db, payment, body.payment_id)
        db.commit()
        db.refresh(payment)
        return {**result, "status": payment.status, "payment_id": payment.id}
    if provider_status == "failed":
        payment.status = "failed"
        payment.gateway_payment_id = body.payment_id
        payment.failure_reason = provider_payment.get("error_description") or "Payment failed at the provider."
        db.commit()
        return {"credited": False, "status": "failed", "payment_id": payment.id}

    payment.status = "pending"
    payment.gateway_payment_id = body.payment_id
    db.commit()
    return {"credited": False, "status": "pending", "payment_id": payment.id}


@router.post("/{user_id}/payments/cancel")
def cancel_payment(
    user_id: int,
    body: schemas.PaymentCancel,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    user_id = auth.verify_user_ownership(user_id, user)
    payment = db.query(models.WalletPayment).filter_by(
        user_id=user_id, gateway_order_id=body.order_id
    ).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment order not found for this user.")
    if payment.status == "captured":
        return {"cancelled": False, "status": "captured", "credited": True}
    if payment.status not in {"failed", "cancelled"}:
        payment.status = "cancelled"
        payment.failure_reason = "Checkout was dismissed before payment confirmation."
        db.commit()
    return {"cancelled": True, "status": payment.status, "credited": False}


@router.post("/payments/razorpay/webhook")
async def razorpay_webhook(
    request: Request,
    signature: str = Header(None, alias="X-Razorpay-Signature"),
    provider_event_id: str = Header(None, alias="X-Razorpay-Event-Id"),
    db: Session = Depends(database.get_db),
):
    payment_service.get_razorpay_credentials()
    webhook_secret = os.getenv("RAZORPAY_WEBHOOK_SECRET", "").strip()
    if not webhook_secret:
        raise HTTPException(status_code=503, detail="Razorpay webhook verification is not configured.")
    if not signature:
        raise HTTPException(status_code=400, detail="Missing Razorpay webhook signature.")

    raw_body = await request.body()
    if not payment_service.verify_webhook_signature(raw_body, signature, webhook_secret):
        raise HTTPException(status_code=400, detail="Razorpay webhook signature verification failed.")
    try:
        payload = json.loads(raw_body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise HTTPException(status_code=400, detail="Webhook payload is not valid JSON.")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Webhook payload must be a JSON object.")

    event_type = payload.get("event")
    event_id = provider_event_id or hashlib.sha256(raw_body).hexdigest()
    if len(event_id) > 128:
        raise HTTPException(status_code=400, detail="Webhook event identifier is invalid.")
    existing_event = db.query(models.PaymentWebhookEvent).filter_by(event_id=event_id).first()
    if existing_event:
        return {"received": True, "duplicate": True, "status": existing_event.processing_status}

    event = models.PaymentWebhookEvent(event_id=event_id, event_type=str(event_type or "unknown"))
    db.add(event)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return {"received": True, "duplicate": True}

    event_payload = payload.get("payload")
    payment_payload = event_payload.get("payment") if isinstance(event_payload, dict) else None
    payment_entity = payment_payload.get("entity") if isinstance(payment_payload, dict) else None
    if event_type not in {"payment.captured", "payment.failed", "payment.authorized"}:
        event.processing_status = "ignored"
        event.processed_at = datetime.utcnow()
        db.commit()
        return {"received": True, "status": "ignored"}

    if not isinstance(payment_entity, dict):
        event.processing_status = "rejected"
        event.processed_at = datetime.utcnow()
        db.commit()
        raise HTTPException(status_code=400, detail="Webhook payment entity is missing or invalid.")
    order_id = payment_entity.get("order_id")
    gateway_payment_id = payment_entity.get("id")
    payment = db.query(models.WalletPayment).filter_by(gateway_order_id=order_id).first()
    if not payment:
        event.processing_status = "unmatched"
        event.processed_at = datetime.utcnow()
        db.commit()
        return {"received": True, "status": "unmatched"}
    event.payment_id = payment.id
    if (
        not gateway_payment_id
        or payment_entity.get("amount") != payment.amount_paise
        or payment_entity.get("currency") != payment.currency
    ):
        event.processing_status = "rejected"
        event.processed_at = datetime.utcnow()
        db.commit()
        raise HTTPException(status_code=400, detail="Webhook payment does not match the stored order.")

    if event_type == "payment.captured":
        if payment_entity.get("status") != "captured":
            raise HTTPException(status_code=400, detail="Captured webhook does not report captured status.")
        _credit_verified_payment(db, payment, gateway_payment_id)
        event.processing_status = "credited"
    elif event_type == "payment.failed":
        payment.status = "failed"
        payment.gateway_payment_id = gateway_payment_id
        payment.failure_reason = (
            payment_entity.get("error_description")
            or payment_entity.get("error_reason")
            or "Payment failed at the provider."
        )
        event.processing_status = "failed"
    else:
        payment.status = "pending"
        payment.gateway_payment_id = gateway_payment_id
        event.processing_status = "authorized"

    event.processed_at = datetime.utcnow()
    db.commit()
    return {"received": True, "status": event.processing_status}


@router.post("/{user_id}/topups")
def top_up_disabled(
    user_id: int,
    body: schemas.TopUpCreate,
    user: models.User = Depends(auth.get_current_user),
):
    auth.verify_user_ownership(user_id, user)
    raise HTTPException(
        status_code=410,
        detail="Direct wallet top-ups are disabled. Use the verified payment checkout.",
    )
