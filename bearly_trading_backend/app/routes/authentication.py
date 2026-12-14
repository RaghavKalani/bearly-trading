import hashlib
from datetime import datetime, timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import auth, crud, database, models, schemas


router = APIRouter(prefix="/api/auth", tags=["Authentication"])
LOGIN_WINDOW = timedelta(minutes=15)
PAIR_LIMIT = 8
IP_LIMIT = 30


def _rate_limit_keys(email: str, ip_address: str) -> tuple[str, str]:
    pair = hashlib.sha256(f"{email}:{ip_address}".encode("utf-8")).hexdigest()
    ip = hashlib.sha256(f"ip:{ip_address}".encode("utf-8")).hexdigest()
    return pair, ip


def _check_login_rate_limit(db: Session, email: str, ip_address: str):
    pair_key, ip_key = _rate_limit_keys(email, ip_address)
    counts = dict(
        db.query(models.AuthLoginAttempt.identifier_hash, func.count(models.AuthLoginAttempt.id))
        .filter(
            models.AuthLoginAttempt.identifier_hash.in_([pair_key, ip_key]),
            models.AuthLoginAttempt.attempted_at >= datetime.utcnow() - LOGIN_WINDOW,
        )
        .group_by(models.AuthLoginAttempt.identifier_hash)
        .all()
    )
    if counts.get(pair_key, 0) >= PAIR_LIMIT or counts.get(ip_key, 0) >= IP_LIMIT:
        raise HTTPException(
            status_code=429,
            detail="Too many sign-in attempts. Please wait and try again.",
            headers={"Retry-After": str(int(LOGIN_WINDOW.total_seconds()))},
        )


def _record_failed_login(db: Session, email: str, ip_address: str):
    now = datetime.utcnow()
    pair_key, ip_key = _rate_limit_keys(email, ip_address)
    db.add_all(
        [
            models.AuthLoginAttempt(identifier_hash=pair_key, attempted_at=now),
            models.AuthLoginAttempt(identifier_hash=ip_key, attempted_at=now),
        ]
    )
    db.query(models.AuthLoginAttempt).filter(
        models.AuthLoginAttempt.attempted_at < now - timedelta(days=1)
    ).delete(synchronize_session=False)
    db.commit()


def _clear_pair_failures(db: Session, email: str, ip_address: str):
    pair_key, _ = _rate_limit_keys(email, ip_address)
    db.query(models.AuthLoginAttempt).filter_by(identifier_hash=pair_key).delete(
        synchronize_session=False
    )


def _ensure_profile(db: Session, user: models.User) -> models.UserProfile:
    profile = db.query(models.UserProfile).filter_by(user_id=user.id).first()
    if not profile:
        profile = models.UserProfile(
            user_id=user.id,
            display_name=user.full_name or user.username,
        )
        db.add(profile)
        db.flush()
    return profile


@router.post("/register", status_code=201)
def register(
    body: schemas.AuthRegister,
    request: Request,
    response: Response,
    db: Session = Depends(database.get_db),
):
    email = auth.normalize_email(str(body.email))
    full_name = body.full_name.strip()
    if not full_name:
        raise HTTPException(status_code=422, detail="Full name is required.")
    if db.query(models.User).filter_by(normalized_email=email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user = models.User(
        username=f"trader_{uuid4().hex[:16]}",
        email=email,
        normalized_email=email,
        full_name=full_name,
        password_hash=auth.hash_password(body.password),
        account_status="active",
        email_verified=False,
    )
    db.add(user)
    try:
        db.flush()
        db.add(
            models.UserProfile(
                user_id=user.id,
                display_name=full_name,
            )
        )
        crud.initialize_user(db, user)
        session, session_token, csrf_token = auth.create_session(db, user, request)
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists.",
        )

    auth.set_session_cookies(response, session_token, session.expires_at)
    return {**auth.user_payload(user), "csrf_token": csrf_token}


@router.post("/login")
def login(
    body: schemas.AuthLogin,
    request: Request,
    response: Response,
    db: Session = Depends(database.get_db),
):
    email = auth.normalize_email(str(body.email))
    ip_address = request.client.host if request.client else "unknown"
    _check_login_rate_limit(db, email, ip_address)

    user = db.query(models.User).filter_by(normalized_email=email).first()
    stored_hash = (
        (user.password_hash or user.hashed_password)
        if user
        else None
    )
    if not user or not auth.verify_password(body.password, stored_hash):
        _record_failed_login(db, email, ip_address)
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if user.account_status != "active":
        raise HTTPException(status_code=403, detail="This account is currently unavailable.")

    if auth.is_legacy_password_hash(stored_hash):
        user.password_hash = auth.hash_password(body.password)
        user.hashed_password = None
    user.last_login_at = datetime.utcnow()
    profile = _ensure_profile(db, user)
    _clear_pair_failures(db, email, ip_address)
    session, session_token, csrf_token = auth.create_session(
        db,
        user,
        request,
        remember_me=body.remember_me,
    )
    db.commit()

    auth.set_session_cookies(response, session_token, session.expires_at)
    return {**auth.user_payload(user, profile), "csrf_token": csrf_token}


@router.get("/me")
def current_session(
    request: Request,
    user: models.User = Depends(auth.get_current_user),
    session: models.AuthSession = Depends(auth.get_current_session),
    db: Session = Depends(database.get_db),
):
    profile = _ensure_profile(db, user)
    session_token = request.cookies[auth.SESSION_COOKIE_NAME]
    csrf_token = auth.csrf_token_for_session(session_token)
    session.csrf_token_hash = auth.token_hash(csrf_token)
    db.commit()
    return {
        **auth.user_payload(user, profile),
        "csrf_token": csrf_token,
        "current_session": {
            "created_at": session.created_at.isoformat(),
            "expires_at": session.expires_at.isoformat(),
            "last_activity_at": session.last_activity_at.isoformat(),
            "user_agent": session.user_agent,
        },
    }


@router.post("/logout")
def logout(
    response: Response,
    session: models.AuthSession = Depends(auth.get_current_session),
    db: Session = Depends(database.get_db),
):
    session.revoked_at = datetime.utcnow()
    db.commit()
    auth.clear_session_cookies(response)
    return {"logged_out": True}


@router.post("/logout-all")
def logout_all(
    response: Response,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    now = datetime.utcnow()
    db.query(models.AuthSession).filter(
        models.AuthSession.user_id == user.id,
        models.AuthSession.revoked_at.is_(None),
    ).update({models.AuthSession.revoked_at: now}, synchronize_session=False)
    db.commit()
    auth.clear_session_cookies(response)
    return {"logged_out": True, "sessions_revoked": True}


@router.post("/change-password")
def change_password(
    body: schemas.ChangePassword,
    response: Response,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    stored_hash = user.password_hash or user.hashed_password
    if not auth.verify_password(body.current_password, stored_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")

    now = datetime.utcnow()
    user.password_hash = auth.hash_password(body.new_password)
    user.hashed_password = None
    user.updated_at = now
    db.query(models.AuthSession).filter(
        models.AuthSession.user_id == user.id,
        models.AuthSession.revoked_at.is_(None),
    ).update({models.AuthSession.revoked_at: now}, synchronize_session=False)
    db.commit()
    auth.clear_session_cookies(response)
    return {"password_changed": True, "message": "Password changed. Please sign in again."}


@router.post("/forgot-password", status_code=503)
def forgot_password(_: schemas.EmailRequest):
    raise HTTPException(
        status_code=503,
        detail="Email-based password recovery is not available yet. Contact support for assistance.",
    )


@router.post("/reset-password", status_code=503)
def reset_password(_: dict):
    raise HTTPException(status_code=503, detail="Email-based password recovery is not available yet.")


@router.post("/verify-email", status_code=503)
def verify_email(_: dict):
    raise HTTPException(status_code=503, detail="Email verification is not available yet.")


@router.post("/resend-verification", status_code=503)
def resend_verification(_: schemas.EmailRequest):
    raise HTTPException(status_code=503, detail="Email verification is not available yet.")

