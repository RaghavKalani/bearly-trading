import csv
import hashlib
import io
from datetime import datetime, timedelta

import requests
from sqlalchemy.orm import Session

from app import models
from app.feature_data import STOCKS, _price


NIFTY_50_URL = "https://www.niftyindices.com/IndexConstituent/ind_nifty50list.csv"
NIFTY_500_URL = "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv"
INDEX_FILES = (("NIFTY 50", NIFTY_50_URL), ("NIFTY 500", NIFTY_500_URL))


def parse_constituents(csv_text):
    reader = csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff")))
    if not reader.fieldnames:
        raise ValueError("Constituent CSV has no header")

    stocks = {}
    for row in reader:
        values = {
            (key or "").strip().lower(): (value or "").strip()
            for key, value in row.items()
        }
        symbol = values.get("symbol", "").upper()
        name = values.get("company name") or values.get("company") or ""
        if not symbol or not name:
            continue
        stocks[symbol] = {
            "name": name,
            "sector": values.get("industry") or values.get("sector") or "Unclassified",
            "series": (values.get("series") or "EQ").upper(),
        }
    return stocks


def fetch_constituents():
    result = {}
    for index_name, url in INDEX_FILES:
        response = requests.get(
            url,
            timeout=30,
            headers={"User-Agent": "Bearly-Trading stock-universe sync"},
        )
        response.raise_for_status()
        stocks = parse_constituents(response.content.decode("utf-8-sig"))
        minimum = 45 if index_name == "NIFTY 50" else 450
        if len(stocks) < minimum:
            raise ValueError(
                f"{index_name} constituent file contained only {len(stocks)} valid rows"
            )
        result[index_name] = stocks
    return result


def _stable_stock_index(symbol):
    for index, stock in enumerate(STOCKS):
        if stock[0] == symbol:
            return index
    return int(hashlib.sha256(symbol.encode()).hexdigest()[:8], 16) % 5000


def sync_nse_universe(db: Session, constituents, synced_at=None):
    synced_at = synced_at or datetime.utcnow()
    members = {}
    for index_name, stocks in constituents.items():
        for symbol, stock in stocks.items():
            members.setdefault(symbol, {"stock": stock, "indices": set()})
            members[symbol]["indices"].add(index_name)
            if index_name == "NIFTY 50":
                members[symbol]["stock"] = stock

    existing = {
        instrument.symbol: instrument
        for instrument in db.query(models.MarketInstrument).all()
    }
    for symbol, instrument in existing.items():
        if symbol not in members:
            instrument.trading_eligible = False

    known_bases = {symbol: base for symbol, _, _, base in STOCKS}
    existing_candles = {
        symbol
        for (symbol,) in db.query(models.MarketCandle.symbol)
        .filter(models.MarketCandle.timeframe == "1D")
        .distinct()
        .all()
    }
    candle_rows = []
    for symbol, membership in members.items():
        stock = membership["stock"]
        instrument = existing.get(symbol)
        stock_index = _stable_stock_index(symbol)
        current = _price(symbol, stock_index, 365)
        previous = _price(symbol, stock_index, 364)
        base = known_bases.get(symbol, current)
        eligible = stock["series"] == "EQ"
        if not instrument:
            instrument = models.MarketInstrument(symbol=symbol)
            db.add(instrument)
            existing[symbol] = instrument
        instrument.name = stock["name"]
        instrument.sector = stock["sector"]
        instrument.exchange = "NSE"
        instrument.series = stock["series"]
        instrument.trading_eligible = eligible
        instrument.base_price = base
        instrument.current_price = current
        instrument.previous_close = previous
        instrument.change = round(current - previous, 2)
        instrument.percent_change = round((current - previous) * 100 / previous, 2)
        digest = int(hashlib.sha256(symbol.encode()).hexdigest()[:8], 16)
        instrument.volume = 25000 + digest % 300000
        instrument.price_source = "SIMULATED"
        instrument.stock_master_source = "NSE_NIFTY_INDEX_CSV"
        instrument.source_updated_at = synced_at

        if symbol not in existing_candles:
            for candle_index in range(365):
                timestamp = (synced_at - timedelta(days=364 - candle_index)).replace(
                    hour=0, minute=0, second=0, microsecond=0
                )
                close = _price(symbol, stock_index, candle_index)
                open_price = _price(symbol, stock_index, candle_index - 1)
                high = round(max(open_price, close) * 1.004, 2)
                low = round(min(open_price, close) * 0.996, 2)
                candle_rows.append({
                    "symbol": symbol,
                    "timeframe": "1D",
                    "timestamp": timestamp,
                    "open": open_price,
                    "high": high,
                    "low": low,
                    "close": close,
                    "volume": 25000 + ((candle_index * 7919 + stock_index * 101) % 400000),
                })

    db.query(models.StockIndexMembership).delete(synchronize_session=False)
    db.add_all(
        models.StockIndexMembership(symbol=symbol, index_code=index_name)
        for symbol, membership in members.items()
        for index_name in membership["indices"]
    )
    if candle_rows:
        db.bulk_insert_mappings(models.MarketCandle, candle_rows)
    db.commit()
    return {
        "constituents": len(members),
        "nifty_50": len(constituents.get("NIFTY 50", {})),
        "nifty_500": len(constituents.get("NIFTY 500", {})),
        "eligible": sum(
            1 for stock in members.values() if stock["stock"]["series"] == "EQ"
        ),
    }


def sync_from_nse(db: Session):
    return sync_nse_universe(db, fetch_constituents())
