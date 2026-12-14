import hashlib
import random
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from math import log


REGIME_DRIFT = {
    "bullish": 0.0015,
    "neutral": 0.0,
    "bearish": -0.0015,
}
NORMAL_RETURN_LIMIT = 0.10
OCCASIONAL_EVENT_RANGE = (0.15, 0.20)
EXTREME_EVENT_RANGE = (0.50, 0.75)
EXTREME_EVENT_TYPES = {"flash_crash", "mega_rally"}

REGIME_TRANSITIONS = {
    "bullish": (("bullish", 0.88), ("neutral", 0.10), ("bearish", 0.02)),
    "neutral": (("bullish", 0.08), ("neutral", 0.84), ("bearish", 0.08)),
    "bearish": (("bullish", 0.02), ("neutral", 0.10), ("bearish", 0.88)),
}


@dataclass(frozen=True)
class PriceUpdate:
    price: float
    change: float
    percent_change: float
    momentum: float
    volume: int
    simulated_market_cap: float | None
    normal_return: float


def seeded_random(cycle_id):
    seed = int(hashlib.sha256(cycle_id.encode("utf-8")).hexdigest()[:16], 16)
    return random.Random(seed)


def choose_regime(previous, rng):
    choices = REGIME_TRANSITIONS.get(previous, REGIME_TRANSITIONS["neutral"])
    return rng.choices(
        [regime for regime, _ in choices],
        weights=[weight for _, weight in choices],
        k=1,
    )[0]


def _round_to_tick(price, tick_size):
    tick = Decimal(str(tick_size))
    value = Decimal(str(max(price, tick_size)))
    rounded = (value / tick).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * tick
    return float(rounded)


def simulate_prices(
    instruments,
    previous_regime,
    active_events,
    already_applied_event_ids,
    rng,
    settings,
):
    """Return one deterministic price update per instrument for a single cycle."""
    regime = choose_regime(previous_regime, rng)
    market_return = REGIME_DRIFT[regime] + rng.gauss(0, settings.market_volatility)
    sector_returns = {
        sector: rng.gauss(0, settings.sector_volatility)
        for sector in {instrument.sector for instrument in instruments}
    }

    updates = {}
    for instrument in instruments:
        old_price = float(instrument.current_price)
        if old_price <= 0:
            raise ValueError(f"Current price for {instrument.symbol} must be positive.")

        sector_multiplier = (settings.volatility_by_sector or {}).get(
            instrument.sector, 1.0
        )
        stock_return = rng.gauss(
            0,
            settings.stock_volatility * sector_multiplier,
        )
        mean_reversion = 0.0
        base_price = float(instrument.base_price or old_price)
        if base_price > 0:
            mean_reversion = settings.mean_reversion_weight * log(base_price / old_price)
        normal_return = (
            market_return
            + sector_returns[instrument.sector]
            + stock_return
            + settings.momentum_weight * float(instrument.market_momentum or 0.0)
            + mean_reversion
        )
        ordinary_return = max(
            -NORMAL_RETURN_LIMIT,
            min(NORMAL_RETURN_LIMIT, normal_return),
        )
        event_multiplier = 1.0
        storm_multiplier = 1.0

        for event in active_events:
            if event.event_id in already_applied_event_ids:
                if event.event_type == "volatility_storm" and _event_targets(event, instrument):
                    storm_return = rng.gauss(
                        0,
                        settings.stock_volatility * event.sensitivity,
                    )
                    storm_return = max(-0.10, min(0.10, storm_return))
                    storm_multiplier *= 1 + storm_return
                continue
            if _event_targets(event, instrument):
                minimum, maximum = (
                    EXTREME_EVENT_RANGE
                    if event.event_type in EXTREME_EVENT_TYPES
                    else OCCASIONAL_EVENT_RANGE
                )
                event_magnitude = max(
                    minimum,
                    min(maximum, event.magnitude * event.sensitivity),
                )
                event_return = event.direction * event_magnitude
                event_multiplier *= max(0.0, 1 + event_return)

        new_price = _round_to_tick(
            old_price * (1 + ordinary_return) * event_multiplier * storm_multiplier,
            settings.tick_size,
        )
        actual_return = (new_price - old_price) / old_price
        new_momentum = (
            settings.momentum_decay * float(instrument.market_momentum or 0.0)
            + (1 - settings.momentum_decay) * actual_return
        )
        shares_outstanding = instrument.shares_outstanding
        simulated_market_cap = (
            round(new_price * float(shares_outstanding), 2)
            if shares_outstanding is not None and float(shares_outstanding) > 0
            else None
        )
        updates[instrument.symbol] = PriceUpdate(
            price=new_price,
            change=round(new_price - old_price, 2),
            percent_change=round(actual_return * 100, 4),
            momentum=new_momentum,
            volume=max(0, int(abs(actual_return) * 100_000)),
            simulated_market_cap=simulated_market_cap,
            normal_return=normal_return,
        )
    return regime, market_return, updates


def _event_targets(event, instrument):
    if event.scope == "MARKET":
        return True
    if event.scope == "SECTOR":
        return event.sector == instrument.sector
    return event.scope == "STOCK" and event.symbol == instrument.symbol
