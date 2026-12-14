import json
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


ENGINE_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ENGINE_ROOT.parent
BACKEND_ROOT = PROJECT_ROOT / "bearly_trading_backend"
load_dotenv(ENGINE_ROOT / ".env", override=False)

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if not DATABASE_URL:
    raise RuntimeError(
        "Set DATABASE_URL in market_engine/.env or the process environment."
    )


@dataclass(frozen=True)
class SimulationSettings:
    cycle_seconds: int = 5
    tick_size: float = 0.01
    market_volatility: float = 0.010
    sector_volatility: float = 0.007
    stock_volatility: float = 0.026
    momentum_weight: float = 0.12
    momentum_decay: float = 0.80
    mean_reversion_weight: float = 0.0005
    normal_event_probability: float = 0.00002
    extreme_event_probability: float = 0.000001
    lease_seconds: int = 30
    volatility_by_sector: dict = None

    def __post_init__(self):
        if self.cycle_seconds <= 0 or self.tick_size <= 0:
            raise ValueError("Cycle interval and tick size must be positive.")
        if self.lease_seconds <= self.cycle_seconds:
            raise ValueError("The engine lease must exceed the cycle interval.")
        if not 0 <= self.momentum_decay < 1:
            raise ValueError("momentum_decay must be in the range [0, 1).")
        for name in (
            "market_volatility",
            "sector_volatility",
            "stock_volatility",
            "mean_reversion_weight",
            "normal_event_probability",
            "extreme_event_probability",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} cannot be negative.")
        if self.normal_event_probability + self.extreme_event_probability > 1:
            raise ValueError("Combined market event probabilities cannot exceed one.")


@dataclass(frozen=True)
class EngineSettings:
    simulation: SimulationSettings
    reference_sync_enabled: bool = False
    reference_sync_interval_days: int = 7
    reference_sync_retry_days: int = 1


def load_settings(path=None):
    settings_path = Path(path) if path else ENGINE_ROOT / "settings.json"
    values = {}
    if settings_path.exists():
        with settings_path.open(encoding="utf-8") as settings_file:
            values = json.load(settings_file)
    simulation = SimulationSettings(**values.get("simulation", {}))
    reference_sync = values.get("reference_sync", {})
    return EngineSettings(
        simulation=simulation,
        reference_sync_enabled=bool(reference_sync.get("enabled", False)),
        reference_sync_interval_days=int(reference_sync.get("interval_days", 7)),
        reference_sync_retry_days=int(reference_sync.get("retry_days", 1)),
    )
