import hashlib
import hmac
import logging
import os

import requests
from fastapi import HTTPException

logger = logging.getLogger(__name__)
RAZORPAY_API = "https://api.razorpay.com/v1"


def get_razorpay_credentials():
    mode = os.getenv("RAZORPAY_MODE", "test").strip().lower()
    if mode not in {"test", "live"}:
        raise HTTPException(status_code=503, detail="RAZORPAY_MODE must be test or live")
    if mode == "live" and os.getenv("RAZORPAY_LIVE_APPROVED", "").lower() != "true":
        raise HTTPException(
            status_code=503,
            detail="Live payments are disabled until merchant approval is confirmed.",
        )

    key_id = os.getenv("RAZORPAY_KEY_ID", "").strip()
    key_secret = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
    expected_prefix = "rzp_test_" if mode == "test" else "rzp_live_"
    if not key_id or not key_secret:
        raise HTTPException(
            status_code=503,
            detail="Razorpay credentials are not configured. See the backend environment setup.",
        )
    if not key_id.startswith(expected_prefix):
        raise HTTPException(
            status_code=503,
            detail=f"RAZORPAY_KEY_ID does not match RAZORPAY_MODE={mode}.",
        )
    return mode, key_id, key_secret


def create_order(key_id, key_secret, amount_paise, receipt, user_id, payment_id):
    try:
        response = requests.post(
            f"{RAZORPAY_API}/orders",
            auth=(key_id, key_secret),
            json={
                "amount": amount_paise,
                "currency": "INR",
                "receipt": receipt,
                "notes": {
                    "user_id": str(user_id),
                    "wallet_payment_id": str(payment_id),
                },
            },
            timeout=(5, 20),
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        logger.exception("Razorpay order creation failed for wallet payment %s", payment_id)
        raise HTTPException(
            status_code=502,
            detail="The payment provider could not create an order. No wallet credit was added.",
        )

    if (
        not isinstance(payload, dict)
        or not payload.get("id")
        or payload.get("amount") != amount_paise
        or payload.get("currency") != "INR"
    ):
        logger.error("Razorpay returned an invalid order for wallet payment %s", payment_id)
        raise HTTPException(
            status_code=502,
            detail="The payment provider returned invalid order details. No wallet credit was added.",
        )
    return payload


def fetch_payment(key_id, key_secret, payment_id):
    try:
        response = requests.get(
            f"{RAZORPAY_API}/payments/{payment_id}",
            auth=(key_id, key_secret),
            timeout=(5, 20),
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        logger.exception("Razorpay payment lookup failed for payment %s", payment_id)
        raise HTTPException(
            status_code=502,
            detail="Payment status could not be confirmed with the provider.",
        )
    if not isinstance(payload, dict):
        raise HTTPException(status_code=502, detail="The payment provider returned an invalid response.")
    return payload


def verify_checkout_signature(order_id, payment_id, signature, key_secret):
    expected = hmac.new(
        key_secret.encode("utf-8"),
        f"{order_id}|{payment_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def verify_webhook_signature(raw_body, signature, webhook_secret):
    expected = hmac.new(
        webhook_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)
