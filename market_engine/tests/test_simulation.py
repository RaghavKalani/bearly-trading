import os
import random
from types import SimpleNamespace

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from market_engine.app.config import SimulationSettings
from datetime import datetime, timezone

from market_engine.app.events.generator import OCCASIONAL_EVENT_TYPES, create_event
from market_engine.app.simulation.pricing import (
    NORMAL_RETURN_LIMIT,
    _round_to_tick,
    seeded_random,
    simulate_prices,
)


def _instrument(symbol="ABC", sector="Energy", price=100.0, volatility=0.0):
    return SimpleNamespace(
        symbol=symbol,
        sector=sector,
        current_price=price,
        base_price=price,
        market_momentum=0.0,
        shares_outstanding=None,
        volatility=volatility,
    )


def test_seeded_cycle_is_repeatable_and_keeps_prices_positive_on_extreme_shock():
    settings = SimulationSettings(
        market_volatility=0,
        sector_volatility=0,
        stock_volatility=0,
        momentum_weight=0,
        mean_reversion_weight=0,
        normal_event_probability=0,
        extreme_event_probability=0,
    )
    instrument = _instrument(price=0.01)
    event = SimpleNamespace(
        event_id="shock",
        event_type="flash_crash",
        scope="STOCK",
        symbol="ABC",
        sector=None,
        direction=-1,
        magnitude=0.75,
        sensitivity=1.0,
    )

    first = simulate_prices(
        [instrument], "neutral", [event], set(), seeded_random("cycle-1"), settings
    )
    second = simulate_prices(
        [instrument], "neutral", [event], set(), seeded_random("cycle-1"), settings
    )

    assert first == second
    assert first[2]["ABC"].price > 0
    assert round(first[2]["ABC"].price / settings.tick_size) == (
        first[2]["ABC"].price / settings.tick_size
    )


def test_normal_movement_has_target_average_absolute_magnitude():
    settings = SimulationSettings(
        normal_event_probability=0,
        extreme_event_probability=0,
    )
    changes = []
    for seed in range(1200):
        instrument = _instrument()
        _, _, updates = simulate_prices(
            [instrument],
            "neutral",
            [],
            set(),
            random.Random(seed),
            settings,
        )
        changes.append(abs(updates["ABC"].percent_change))

    mean_absolute_change = sum(changes) / len(changes)
    assert 1.8 <= mean_absolute_change <= 3.2


def test_ordinary_movement_tails_are_capped_without_capping_event_shocks():
    settings = SimulationSettings(
        market_volatility=0,
        sector_volatility=0,
        stock_volatility=0.26,
        momentum_weight=0,
        mean_reversion_weight=0,
        normal_event_probability=0,
        extreme_event_probability=0,
    )
    changes = []
    for seed in range(1200):
        _, _, updates = simulate_prices(
            [_instrument()],
            "neutral",
            [],
            set(),
            random.Random(seed),
            settings,
        )
        changes.append(updates["ABC"].percent_change)

    assert min(changes) >= -NORMAL_RETURN_LIMIT * 100
    assert max(changes) <= NORMAL_RETURN_LIMIT * 100
    assert min(changes) <= -9.9
    assert max(changes) >= 9.9


def test_sector_volatility_profiles_create_different_movement():
    settings = SimulationSettings(
        market_volatility=0,
        sector_volatility=0,
        stock_volatility=0.03,
        momentum_weight=0,
        mean_reversion_weight=0,
        normal_event_probability=0,
        extreme_event_probability=0,
        volatility_by_sector={"quiet": 0.5, "volatile": 2.0},
    )
    quiet_changes = []
    volatile_changes = []
    for seed in range(500):
        for sector, changes in (("quiet", quiet_changes), ("volatile", volatile_changes)):
            _, _, updates = simulate_prices(
                [_instrument(sector=sector)],
                "neutral",
                [],
                set(),
                random.Random(seed),
                settings,
            )
            changes.append(abs(updates["ABC"].percent_change))

    assert sum(volatile_changes) / len(volatile_changes) > (
        sum(quiet_changes) / len(quiet_changes)
    )


def test_shocks_use_separate_configured_ranges_and_events_do_not_stack():
    instrument = _instrument()
    normal_settings = SimulationSettings(
        normal_event_probability=1,
        extreme_event_probability=0,
    )
    extreme_settings = SimulationSettings(
        normal_event_probability=0,
        extreme_event_probability=1,
    )
    normal = create_event(
        [instrument], datetime(2030, 1, 1, tzinfo=timezone.utc),
        random.Random(12), normal_settings, 0
    )
    extreme = create_event(
        [instrument], datetime(2030, 1, 1, tzinfo=timezone.utc),
        random.Random(12), extreme_settings, 0
    )

    assert normal.event_type in OCCASIONAL_EVENT_TYPES
    assert 0.15 <= normal.magnitude <= 0.20
    assert 0.95 <= normal.sensitivity <= 1.05
    assert extreme.event_type in {"flash_crash", "mega_rally"}
    assert 0.50 <= extreme.magnitude <= 0.75
    assert 0.95 <= extreme.sensitivity <= 1.05
    assert create_event(
        [instrument], datetime(2030, 1, 1, tzinfo=timezone.utc),
        random.Random(12), extreme_settings, 1
    ) is None


def test_positive_and_negative_extreme_shocks_are_separate_from_capped_ordinary_return():
    settings = SimulationSettings(
        market_volatility=0.20,
        sector_volatility=0,
        stock_volatility=0,
        momentum_weight=0,
        mean_reversion_weight=0,
        normal_event_probability=0,
        extreme_event_probability=0,
    )
    for direction, magnitude, sensitivity in (
        (-1, 0.50, 0.95),
        (-1, 0.75, 1.05),
        (1, 0.50, 0.95),
        (1, 0.75, 1.05),
    ):
        instrument = _instrument()
        event = SimpleNamespace(
            event_id=f"extreme-{direction}",
            event_type="flash_crash" if direction < 0 else "mega_rally",
            scope="STOCK",
            symbol="ABC",
            sector=None,
            direction=direction,
            magnitude=magnitude,
            sensitivity=sensitivity,
        )
        _, _, updates = simulate_prices(
            [instrument],
            "neutral",
            [event],
            set(),
            random.Random(18),
            settings,
        )
        update = updates["ABC"]
        ordinary = max(-NORMAL_RETURN_LIMIT, min(NORMAL_RETURN_LIMIT, update.normal_return))
        effective_magnitude = max(0.50, min(0.75, magnitude * sensitivity))
        expected = ((1 + ordinary) * (1 + direction * effective_magnitude) - 1) * 100
        applied_event_change = (
            update.price / (instrument.current_price * (1 + ordinary)) - 1
        ) * 100

        assert abs(update.percent_change - expected) < 0.02
        assert update.price > 0
        if direction < 0:
            assert -75.01 <= applied_event_change <= -49.99
        else:
            assert 49.99 <= applied_event_change <= 75.01


def test_occasional_shocks_keep_their_configured_effective_range():
    settings = SimulationSettings(
        market_volatility=0,
        sector_volatility=0,
        stock_volatility=0,
        momentum_weight=0,
        mean_reversion_weight=0,
        normal_event_probability=0,
        extreme_event_probability=0,
    )
    for direction, magnitude, sensitivity in (
        (-1, 0.15, 0.95),
        (-1, 0.20, 1.05),
        (1, 0.15, 0.95),
        (1, 0.20, 1.05),
    ):
        event = SimpleNamespace(
            event_id=f"occasional-{direction}-{magnitude}",
            event_type="company_shock_negative" if direction < 0 else "company_shock_positive",
            scope="STOCK",
            symbol="ABC",
            sector=None,
            direction=direction,
            magnitude=magnitude,
            sensitivity=sensitivity,
        )
        _, _, updates = simulate_prices(
            [_instrument()],
            "neutral",
            [event],
            set(),
            random.Random(18),
            settings,
        )
        update = updates["ABC"]
        ordinary = max(-NORMAL_RETURN_LIMIT, min(NORMAL_RETURN_LIMIT, update.normal_return))
        effective_magnitude = max(0.15, min(0.20, magnitude * sensitivity))
        expected = ((1 + ordinary) * (1 + direction * effective_magnitude) - 1) * 100

        assert abs(update.percent_change - expected) < 0.02


def test_tick_rounding_uses_half_up_and_enforces_a_positive_minimum():
    assert _round_to_tick(1.005, 0.01) == 1.01
    assert _round_to_tick(-1.0, 0.01) == 0.01


def test_normal_movement_does_not_apply_an_extreme_event_twice():
    settings = SimulationSettings(
        market_volatility=0,
        sector_volatility=0,
        stock_volatility=0,
        momentum_weight=0,
        mean_reversion_weight=0,
        normal_event_probability=0,
        extreme_event_probability=0,
    )
    instrument = _instrument()
    event = SimpleNamespace(
        event_id="rally",
        event_type="mega_rally",
        scope="MARKET",
        symbol=None,
        sector=None,
        direction=1,
        magnitude=0.60,
        sensitivity=1.0,
    )

    first = simulate_prices(
        [instrument], "neutral", [event], set(), random.Random(2), settings
    )[2]["ABC"]
    repeated = simulate_prices(
        [instrument], "neutral", [event], {"rally"}, random.Random(2), settings
    )[2]["ABC"]

    assert 59.0 <= first.percent_change <= 61.0
    assert abs(repeated.percent_change) < 1
