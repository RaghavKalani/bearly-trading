from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import database, models


router = APIRouter(prefix="/market", tags=["Market"])
SORT_COLUMNS = {
    "symbol": models.MarketInstrument.symbol,
    "name": models.MarketInstrument.name,
    "price": models.MarketInstrument.current_price,
    "change": models.MarketInstrument.percent_change,
    "volume": models.MarketInstrument.volume,
}


def _stock_payload(stock):
    return {
        "symbol": stock.symbol,
        "name": stock.name,
        "sector": stock.sector,
        "current_price": stock.current_price,
        "previous_close": stock.previous_close,
        "change": stock.change,
        "percent_change": stock.percent_change,
        "volume": stock.volume,
        "exchange": stock.exchange,
        "series": stock.series,
        "indices": [],
        "market": "SIMULATED",
        "market_status": "SIMULATED SESSION",
    }


def _add_memberships(db, stocks):
    if not stocks:
        return stocks
    symbols = [stock["symbol"] for stock in stocks]
    memberships = db.query(
        models.StockIndexMembership.symbol,
        models.StockIndexMembership.index_code,
    ).filter(models.StockIndexMembership.symbol.in_(symbols)).all()
    by_symbol = {}
    for symbol, index_code in memberships:
        by_symbol.setdefault(symbol, []).append(index_code)
    for stock in stocks:
        stock["indices"] = sorted(by_symbol.get(stock["symbol"], []))
    return stocks


@router.get("/stocks")
def get_stocks(
    q: str = Query(""),
    sector: str = Query(""),
    index: str = Query(""),
    symbols: str = Query(""),
    sort_by: str = Query("symbol"),
    order: str = Query("asc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: Session = Depends(database.get_db),
):
    if sort_by not in SORT_COLUMNS:
        raise HTTPException(
            status_code=400,
            detail="sort_by must be symbol, name, price, change, or volume",
        )
    if order.lower() not in {"asc", "desc"}:
        raise HTTPException(status_code=400, detail="order must be asc or desc")

    query = db.query(models.MarketInstrument).filter(
        models.MarketInstrument.trading_eligible.is_(True)
    )
    if q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            models.MarketInstrument.symbol.ilike(term)
            | models.MarketInstrument.name.ilike(term)
        )
    if sector.strip():
        query = query.filter(models.MarketInstrument.sector == sector.strip())
    if index.strip():
        query = query.join(
            models.StockIndexMembership,
            models.StockIndexMembership.symbol == models.MarketInstrument.symbol,
        ).filter(models.StockIndexMembership.index_code == index.strip())
    if symbols.strip() == "__empty__":
        query = query.filter(models.MarketInstrument.symbol == "")
    elif symbols.strip():
        requested_symbols = {value.strip().upper() for value in symbols.split(",") if value.strip()}
        query = query.filter(models.MarketInstrument.symbol.in_(requested_symbols))

    total = query.distinct().count()
    sort_column = SORT_COLUMNS[sort_by]
    query = query.order_by(sort_column.desc() if order.lower() == "desc" else sort_column.asc())
    instruments = query.distinct().offset((page - 1) * page_size).limit(page_size).all()
    stocks = _add_memberships(db, [_stock_payload(stock) for stock in instruments])

    base_query = db.query(models.MarketInstrument).filter(
        models.MarketInstrument.trading_eligible.is_(True),
        models.MarketInstrument.percent_change.isnot(None),
    )
    gainers = base_query.order_by(models.MarketInstrument.percent_change.desc()).limit(3).all()
    losers = base_query.order_by(models.MarketInstrument.percent_change.asc()).limit(3).all()
    most_active = (
        db.query(models.MarketInstrument)
        .filter(models.MarketInstrument.trading_eligible.is_(True))
        .order_by(models.MarketInstrument.volume.desc())
        .limit(3)
        .all()
    )
    sectors = [
        row[0]
        for row in db.query(models.MarketInstrument.sector)
        .filter(models.MarketInstrument.trading_eligible.is_(True))
        .distinct()
        .order_by(models.MarketInstrument.sector)
        .all()
    ]
    indices = [
        row[0]
        for row in db.query(models.StockIndexMembership.index_code)
        .distinct()
        .order_by(models.StockIndexMembership.index_code)
        .all()
    ]
    return {
        "label": "Simulated OHLC market data - not live prices",
        "market_status": "SIMULATED SESSION",
        "stocks": stocks,
        "total": total,
        "page": page,
        "page_size": page_size,
        "sectors": sectors,
        "indices": indices,
        "top_gainers": _add_memberships(db, [_stock_payload(stock) for stock in gainers]),
        "top_losers": _add_memberships(db, [_stock_payload(stock) for stock in losers]),
        "most_active": _add_memberships(db, [_stock_payload(stock) for stock in most_active]),
    }


@router.get("/stocks/{symbol}")
def get_stock(
    symbol: str,
    timeframe: str = "1D",
    db: Session = Depends(database.get_db),
):
    symbol = symbol.upper()
    stock = db.query(models.MarketInstrument).filter_by(symbol=symbol).first()
    if not stock or not stock.trading_eligible:
        raise HTTPException(status_code=404, detail="Unknown or ineligible stock symbol")
    allowed = {"1D", "1W", "1M", "3M", "6M", "1Y", "ALL"}
    timeframe = timeframe.upper()
    if timeframe not in allowed:
        raise HTTPException(status_code=400, detail="Invalid timeframe")
    limit = {"1D": 1, "1W": 7, "1M": 30, "3M": 90, "6M": 180, "1Y": 365, "ALL": 365}[timeframe]
    candles = (
        db.query(models.MarketCandle)
        .filter_by(symbol=symbol, timeframe="1D")
        .order_by(models.MarketCandle.timestamp.desc())
        .limit(limit)
        .all()
    )
    candles.reverse()
    payload = _stock_payload(stock)
    _add_memberships(db, [payload])
    return {
        **payload,
        "simulated": True,
        "timeframe": timeframe,
        "label": "Simulated OHLC market data - not live prices",
        "history": [
            {
                "timestamp": candle.timestamp.isoformat(),
                "open": candle.open,
                "high": candle.high,
                "low": candle.low,
                "close": candle.close,
                "volume": candle.volume,
            }
            for candle in candles
        ],
    }
