from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app import database, crud, models
from datetime import datetime

router = APIRouter(prefix="/portfolio", tags=["Portfolio"])

@router.get("/{user_id}")
def get_user_portfolio(user_id: int, db: Session = Depends(database.get_db)):
    return crud.get_portfolio(db, user_id)

@router.get("/{user_id}/history")
def get_user_portfolio_history(user_id: int, db: Session = Depends(database.get_db)):
    snapshots = db.query(models.PortfolioSnapshot).filter_by(
        user_id=user_id
    ).order_by(models.PortfolioSnapshot.timestamp.asc()).all()
    if not snapshots:
        wallet = db.query(models.Wallet).filter_by(user_id=user_id).first()
        if wallet:
            snapshots = [models.PortfolioSnapshot(
                user_id=user_id,
                total_value=crud.get_portfolio_value(db, user_id),
                timestamp=wallet.initial_grant_at or datetime.utcnow(),
            )]
    return [
        {"timestamp": snapshot.timestamp.isoformat(), "value": round(snapshot.total_value, 2)}
        for snapshot in snapshots
    ]
