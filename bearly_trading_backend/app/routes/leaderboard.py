from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app import database, crud, models

router = APIRouter(prefix="/leaderboard", tags=["Leaderboard"])

@router.get("/")
def get_leaderboard(db: Session = Depends(database.get_db)):
    return crud.get_leaderboard(db)

@router.get("/bots")
def get_bots(db: Session = Depends(database.get_db)):
    return crud.get_leaderboard(db)

@router.post("/cycle/{cycle_key}")
def run_bot_cycle(cycle_key: str, db: Session = Depends(database.get_db)):
    return crud.run_bot_cycle(db, cycle_key)

@router.get("/bots/{bot_id}/history")
def get_bot_history(bot_id: int, db: Session = Depends(database.get_db)):
    trades = db.query(models.BotTrade).filter_by(bot_id=bot_id).order_by(models.BotTrade.timestamp.desc()).all()
    return [{"id": trade.id, "symbol": trade.symbol, "side": trade.trade_type,
             "quantity": trade.quantity, "price": trade.price,
             "timestamp": trade.timestamp.isoformat()} for trade in trades]

