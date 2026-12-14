from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app import auth, database, models, schemas

router = APIRouter(prefix="/watchlist", tags=["Watchlist"])

@router.get("/me")
def get_my_watchlist(
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return _get_watchlist(user.id, db)


@router.post("/me")
def add_to_my_watchlist(
    body: schemas.WatchlistCreate,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return _add_watchlist(user.id, body, db)


@router.delete("/me/{symbol}")
def remove_from_my_watchlist(
    symbol: str,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return _remove_watchlist(user.id, symbol, db)


@router.get("/{user_id}")
def get_watchlist(
    user_id: int,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return _get_watchlist(auth.verify_user_ownership(user_id, user), db)


@router.post("/{user_id}")
def add_watchlist(
    user_id: int,
    body: schemas.WatchlistCreate,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return _add_watchlist(auth.verify_user_ownership(user_id, user), body, db)


@router.delete("/{user_id}/{symbol}")
def remove_watchlist(
    user_id: int,
    symbol: str,
    user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    return _remove_watchlist(auth.verify_user_ownership(user_id, user), symbol, db)


def _get_watchlist(user_id: int, db: Session):
    return db.query(models.Watchlist).filter_by(user_id=user_id).order_by(models.Watchlist.timestamp.asc()).all()


def _add_watchlist(user_id: int, body: schemas.WatchlistCreate, db: Session):
    symbol = body.symbol.strip().upper()
    instrument = db.query(models.MarketInstrument).filter_by(symbol=symbol).first()
    if not instrument or not instrument.trading_eligible:
        raise HTTPException(status_code=404, detail="Unknown simulated stock symbol")
    existing = db.query(models.Watchlist).filter_by(user_id=user_id, symbol=symbol).first()
    if existing:
        return {"symbol": symbol, "created": False}
    db.add(models.Watchlist(user_id=user_id, symbol=symbol))
    db.commit()
    return {"symbol": symbol, "created": True}


def _remove_watchlist(user_id: int, symbol: str, db: Session):
    row = db.query(models.Watchlist).filter_by(user_id=user_id, symbol=symbol.upper()).first()
    if not row:
        raise HTTPException(status_code=404, detail="Stock is not in watchlist")
    db.delete(row)
    db.commit()
    return {"symbol": symbol.upper(), "deleted": True}
