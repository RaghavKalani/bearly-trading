from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app import auth, database, crud, models

router = APIRouter(prefix="/achievements", tags=["Achievements"])

@router.get("/me")
def get_my_achievements(
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return crud.get_user_achievements(db, user.id)


@router.get("/{user_id}")
def get_achievements(
    user_id: int,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    user_id = auth.verify_user_ownership(user_id, user)
    return crud.get_user_achievements(db, user_id)
