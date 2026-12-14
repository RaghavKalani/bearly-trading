import os
from pathlib import Path

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes import (
    account,
    achievements,
    authentication,
    leaderboard,
    learning,
    market,
    portfolio,
    trading,
    wallet,
    watchlist,
)
from app.database import (
    Base,
    SessionLocal,
    engine,
    ensure_legacy_columns,
    verify_database_connection,
)
from app.feature_service import seed_database

app = FastAPI(
    title="Bearly Trading",
    description="A virtual stock market simulation platform",
    version="1.0.0"
)

configured_origins = os.getenv("FRONTEND_ORIGINS", "").strip()
allowed_origins = (
    [origin.strip() for origin in configured_origins.split(",") if origin.strip()]
    if configured_origins
    else [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://bearly-trading.vercel.app",
        "https://bearly-trading-git-main-raghavkalanis-projects.vercel.app",
    ]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token", "Idempotency-Key", "X-Razorpay-Signature", "X-Razorpay-Event-Id"],
)

@app.get("/")
async def root():
    return {"message": "A virtual stock market simulation platform"}

app.include_router(authentication.router)
app.include_router(account.router)
app.include_router(trading.router)
app.include_router(portfolio.router)
app.include_router(leaderboard.router)
app.include_router(learning.router)
app.include_router(wallet.router)
app.include_router(market.router)
app.include_router(watchlist.router)
app.include_router(achievements.router)

@app.on_event("startup")
def on_startup():
    verify_database_connection()
    ensure_legacy_columns()
    if engine.dialect.name == "postgresql":
        config_path = Path(__file__).resolve().parents[1] / "alembic.ini"
        script = ScriptDirectory.from_config(Config(str(config_path)))
        with engine.connect() as connection:
            current_heads = set(MigrationContext.configure(connection).get_current_heads())
        expected_heads = set(script.get_heads())
        if current_heads != expected_heads:
            raise RuntimeError(
                "The PostgreSQL database schema is not at the current Alembic revision. "
                "Run `python -m alembic upgrade head` before starting the API."
            )
    else:
        Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
