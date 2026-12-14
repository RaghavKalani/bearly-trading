from datetime import date, datetime, time, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app import auth, database, schemas, crud, models

router = APIRouter(prefix="/trading", tags=["Trading"])

@router.post("/trade/{user_id}")
def trade(
    user_id: int,
    trade: schemas.TradeCreate,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    user_id = auth.verify_user_ownership(user_id, user)
    try:
        return crud.execute_trade(db, user_id, trade)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/trade")
def trade_for_current_user(
    trade: schemas.TradeCreate,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    try:
        return crud.execute_trade(db, user.id, trade)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/history")
def get_current_user_trade_history(
    side: str = Query(None),
    symbol: str = Query(None),
    start_date: date = Query(None),
    end_date: date = Query(None),
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return _get_history(db, user.id, side, symbol, start_date, end_date)


@router.get("/history/{user_id}")
def get_trade_history(
    user_id: int,
    side: str = Query(None),
    symbol: str = Query(None),
    start_date: date = Query(None),
    end_date: date = Query(None),
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    user_id = auth.verify_user_ownership(user_id, user)
    return _get_history(db, user_id, side, symbol, start_date, end_date)


def _get_history(db, user_id, side, symbol, start_date, end_date):
    if side and side.lower() not in {"all", "buy", "sell"}:
        raise HTTPException(status_code=400, detail="side must be all, buy, or sell")
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=400, detail="start_date must be on or before end_date")
    start_at = datetime.combine(start_date, time.min) if start_date else None
    end_at = datetime.combine(end_date + timedelta(days=1), time.min) if end_date else None
    return crud.get_trade_history(
        db,
        user_id,
        side=None if not side or side.lower() == "all" else side,
        symbol=symbol,
        start_date=start_at,
        end_date=end_at,
    )