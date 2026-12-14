from dataclasses import dataclass
from datetime import timedelta
from uuid import uuid4


@dataclass(frozen=True)
class EventDraft:
    event_id: str
    event_type: str
    scope: str
    symbol: str | None
    sector: str | None
    direction: int
    magnitude: float
    sensitivity: float
    starts_at: object
    expires_at: object


OCCASIONAL_EVENT_TYPES = (
    "bull_run",
    "market_crash",
    "volatility_storm",
    "sector_rotation",
    "sector_news_positive",
    "sector_news_negative",
    "company_shock_positive",
    "company_shock_negative",
)


def create_event(instruments, now, rng, settings, active_event_count):
    if active_event_count:
        return None
    draw = rng.random()
    if draw < settings.extreme_event_probability:
        event_type = rng.choice(("flash_crash", "mega_rally"))
        direction = -1 if event_type == "flash_crash" else 1
        scope, symbol, sector = "MARKET", None, None
        magnitude = rng.uniform(0.50, 0.75)
        duration_seconds = rng.randint(30, 180)
    elif draw < settings.extreme_event_probability + settings.normal_event_probability:
        event_type = rng.choice(OCCASIONAL_EVENT_TYPES)
        direction = -1 if event_type in {
            "market_crash",
            "sector_news_negative",
            "company_shock_negative",
        } else (
            rng.choice((-1, 1))
            if event_type in {"sector_rotation", "volatility_storm"}
            else 1
        )
        magnitude = rng.uniform(0.15, 0.20)
        scope, symbol, sector = _choose_scope(event_type, instruments, rng)
        duration_seconds = rng.randint(30, 300)
    else:
        return None
    return EventDraft(
        event_id=str(uuid4()),
        event_type=event_type,
        scope=scope,
        symbol=symbol,
        sector=sector,
        direction=direction,
        magnitude=magnitude,
        sensitivity=rng.uniform(0.95, 1.05),
        starts_at=now,
        expires_at=now + timedelta(seconds=duration_seconds),
    )


def _choose_scope(event_type, instruments, rng):
    sectors = sorted({instrument.sector for instrument in instruments})
    if event_type in {"bull_run", "market_crash"}:
        return "MARKET", None, None
    if event_type == "volatility_storm":
        if sectors and rng.random() < 0.5:
            return "SECTOR", None, rng.choice(sectors)
        return "MARKET", None, None
    if event_type == "sector_rotation" or event_type.startswith("sector_"):
        if sectors:
            return "SECTOR", None, rng.choice(sectors)
    stock = rng.choice(instruments)
    return "STOCK", stock.symbol, None
