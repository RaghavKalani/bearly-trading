import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app import database, models


SESSION_COOKIE_NAME = "bearly_session"
CSRF_COOKIE_NAME = "bearly_csrf"
SESSION_DURATION = timedelta(hours=12)
REMEMBERED_SESSION_DURATION = timedelta(days=30)
PASSWORD_HASHER = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)
LEGACY_PASSWORD_CONTEXT = CryptContext(schemes=["bcrypt"], deprecated="auto")


def normalize_email(email: str) -> str:
    return email.strip().casefold()


def hash_password(password: str) -> str:
    return PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        if password_hash.startswith("$argon2"):
            return PASSWORD_HASHER.verify(password_hash, password)
        if password_hash.startswith("$2"):
            return LEGACY_PASSWORD_CONTEXT.verify(password, password_hash)
    except (InvalidHashError, VerificationError, VerifyMismatchError, ValueError):
        return False
    return False


def is_legacy_password_hash(password_hash: str | None) -> bool:
    return bool(password_hash and password_hash.startswith("$2"))


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def csrf_token_for_session(session_token: str) -> str:
    return hmac.new(
        session_token.encode("utf-8"),
        b"bearly-trading-csrf-v1",
        hashlib.sha256,
    ).hexdigest()


def _session_cookie_options() -> tuple[bool, str]:
    is_production = os.getenv("APP_ENV", "").casefold() == "production"
    secure = os.getenv("SESSION_COOKIE_SECURE", str(is_production)).casefold() == "true"
    same_site = os.getenv("SESSION_COOKIE_SAMESITE", "none" if is_production else "lax").casefold()
    if same_site not in {"lax", "strict", "none"}:
        raise RuntimeError("SESSION_COOKIE_SAMESITE must be lax, strict, or none.")
    if same_site == "none" and not secure:
        raise RuntimeError("SameSite=None requires SESSION_COOKIE_SECURE=true.")
    return secure, same_site


def create_session(
    db: Session,
    user: models.User,
    request: Request,
    remember_me: bool = False,
) -> tuple[models.AuthSession, str, str]:
    session_token = secrets.token_urlsafe(32)
    csrf_token = csrf_token_for_session(session_token)
    now = datetime.utcnow()
    duration = REMEMBERED_SESSION_DURATION if remember_me else SESSION_DURATION
    session = models.AuthSession(
        user_id=user.id,
        token_hash=token_hash(session_token),
        csrf_token_hash=token_hash(csrf_token),
        created_at=now,
        last_activity_at=now,
        expires_at=now + duration,
        user_agent=request.headers.get("user-agent", "")[:1000] or None,
        ip_address=request.client.host if request.client else None,
    )
    db.add(session)
    return session, session_token, csrf_token


def set_session_cookies(response, session_token: str, expires_at: datetime):
    secure, same_site = _session_cookie_options()
    max_age = max(0, int((expires_at - datetime.utcnow()).total_seconds()))
    response.set_cookie(
        SESSION_COOKIE_NAME,
        session_token,
        max_age=max_age,
        expires=expires_at.replace(tzinfo=timezone.utc),
        httponly=True,
        secure=secure,
        samesite=same_site,
        path="/",
    )


def clear_session_cookies(response):
    secure, same_site = _session_cookie_options()
    response.delete_cookie(
        SESSION_COOKIE_NAME,
        httponly=True,
        secure=secure,
        samesite=same_site,
        path="/",
    )
    response.delete_cookie(
        CSRF_COOKIE_NAME,
        httponly=False,
        secure=secure,
        samesite=same_site,
        path="/",
    )


def get_current_session(
    request: Request,
    db: Session = Depends(database.get_db),
) -> models.AuthSession:
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(status_code=401, detail="Authentication required.")
    session = db.query(models.AuthSession).filter_by(token_hash=token_hash(raw_token)).first()
    now = datetime.utcnow()
    if not session or session.revoked_at or session.expires_at <= now:
        raise HTTPException(status_code=401, detail="Your session has expired. Please sign in again.")

    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        csrf_header = request.headers.get("x-csrf-token", "")
        if not csrf_header or not hmac.compare_digest(
            token_hash(csrf_header),
            session.csrf_token_hash,
        ):
            raise HTTPException(status_code=403, detail="CSRF validation failed.")

    if now - session.last_activity_at > timedelta(minutes=5):
        session.last_activity_at = now
        db.commit()
    return session


def get_current_user(
    session: models.AuthSession = Depends(get_current_session),
    db: Session = Depends(database.get_db),
) -> models.User:
    user = db.query(models.User).filter_by(id=session.user_id).first()
    if not user or user.account_status != "active":
        raise HTTPException(status_code=403, detail="This account is currently unavailable.")
    return user


def user_payload(user: models.User, profile: models.UserProfile | None = None) -> dict:
    return {
        "id": str(user.public_id),
        "full_name": user.full_name or user.username,
        "display_name": profile.display_name if profile else (user.full_name or user.username),
        "email": user.email,
        "account_status": user.account_status,
        "email_verified": bool(user.email_verified),
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
    }


def verify_user_ownership(requested_user_id: int, user: models.User) -> int:
    if requested_user_id != user.id:
        raise HTTPException(status_code=404, detail="Resource not found.")
    return user.id
