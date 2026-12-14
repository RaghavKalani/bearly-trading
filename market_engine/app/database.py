import sys

from market_engine.app.config import BACKEND_ROOT


backend_path = str(BACKEND_ROOT)
if backend_path not in sys.path:
    sys.path.insert(0, backend_path)

from app import models  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402


__all__ = ["Base", "SessionLocal", "engine", "models"]
