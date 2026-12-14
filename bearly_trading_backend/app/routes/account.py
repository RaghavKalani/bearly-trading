from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import auth, database, models, schemas


router = APIRouter(prefix="/api/users", tags=["Account"])


def _account_payload(user: models.User, profile: models.UserProfile | None) -> dict:
    return {
        **auth.user_payload(user, profile),
        "bio": profile.bio if profile else None,
    }


@router.get("/me")
def get_my_account(
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    profile = db.query(models.UserProfile).filter_by(user_id=user.id).first()
    return _account_payload(user, profile)


@router.patch("/me")
def update_my_account(
    body: schemas.UserProfileUpdate,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    profile = db.query(models.UserProfile).filter_by(user_id=user.id).first()
    if not profile:
        profile = models.UserProfile(
            user_id=user.id,
            display_name=user.full_name or user.username,
        )
        db.add(profile)

    changes = body.model_dump(exclude_unset=True)
    if "full_name" in changes:
        user.full_name = changes["full_name"].strip()
        if not user.full_name:
            raise HTTPException(status_code=422, detail="Full name is required.")
    if "display_name" in changes:
        profile.display_name = changes["display_name"].strip()
        if not profile.display_name:
            raise HTTPException(status_code=422, detail="Display name is required.")
    if "bio" in changes:
        profile.bio = changes["bio"].strip() if changes["bio"] is not None else None
    user.updated_at = datetime.utcnow()
    profile.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(user)
    db.refresh(profile)
    return _account_payload(user, profile)


@router.post("/me/request-deletion", status_code=202)
def request_account_deletion(
    body: schemas.AccountDeletionRequest,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    if not body.confirm:
        raise HTTPException(
            status_code=400,
            detail="Explicit confirmation is required to request account deletion.",
        )
    existing = (
        db.query(models.AccountDeletionRequest)
        .filter_by(user_id=user.id, status="pending")
        .first()
    )
    if existing:
        return {
            "requested": True,
            "status": existing.status,
            "created_at": existing.created_at.isoformat(),
            "message": "A deletion request is already pending. Trading history has not been deleted.",
        }
    request = models.AccountDeletionRequest(user_id=user.id, status="pending")
    db.add(request)
    db.commit()
    db.refresh(request)
    return {
        "requested": True,
        "status": request.status,
        "created_at": request.created_at.isoformat(),
        "message": "Your request has been recorded for review. Trading history has not been deleted.",
    }
