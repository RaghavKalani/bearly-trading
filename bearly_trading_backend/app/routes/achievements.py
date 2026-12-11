from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app import database, crud

router = APIRouter(prefix="/achievements", tags=["Achievements"])

@router.get("/{user_id}")
def get_achievements(user_id: int, db: Session = Depends(database.get_db)):
    return crud.get_user_achievements(db, user_id)
