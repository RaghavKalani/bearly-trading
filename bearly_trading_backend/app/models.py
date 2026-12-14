from sqlalchemy import Column, Integer, String, Float, ForeignKey, DateTime, Boolean, UniqueConstraint, Text, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from uuid import uuid4
from app.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    public_id = Column(String(36), unique=True, nullable=False, default=lambda: str(uuid4()))
    username = Column(String, unique=True, nullable=False)
    email = Column(String, unique=True, nullable=False, index=True)
    normalized_email = Column(String, unique=True, nullable=False, index=True)
    full_name = Column(String, nullable=False, default="")
    password_hash = Column(String, nullable=True)
    account_status = Column(String, nullable=False, default="active")
    email_verified = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=True, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login_at = Column(DateTime, nullable=True)
    hashed_password = Column(String, nullable=True)  # Legacy hashes are upgraded on successful login.
    google_id = Column(String, unique=True, nullable=True, index=True)  # Google OAuth ID

    trades = relationship("Trade", back_populates="user")
    wallet = relationship("Wallet", back_populates="user", uselist=False)


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False, index=True)
    display_name = Column(String, nullable=False)
    profile_picture = Column(String, nullable=True)
    bio = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token_hash = Column(String(64), nullable=False, unique=True)
    csrf_token_hash = Column(String(64), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False, index=True)
    last_activity_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    revoked_at = Column(DateTime, nullable=True)
    user_agent = Column(Text, nullable=True)
    ip_address = Column(String(64), nullable=True)


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token_hash = Column(String(64), nullable=False, unique=True)
    expires_at = Column(DateTime, nullable=False, index=True)
    used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class EmailVerificationToken(Base):
    __tablename__ = "email_verification_tokens"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token_hash = Column(String(64), nullable=False, unique=True)
    expires_at = Column(DateTime, nullable=False, index=True)
    used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class AuthLoginAttempt(Base):
    __tablename__ = "auth_login_attempts"

    id = Column(Integer, primary_key=True)
    identifier_hash = Column(String(64), nullable=False, index=True)
    attempted_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)


class AccountDeletionRequest(Base):
    __tablename__ = "account_deletion_requests"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    status = Column(String, nullable=False, default="pending")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)


class Trade(Base):
    __tablename__ = "trades"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    symbol = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False)
    price = Column(Float, nullable=False)
    trade_type = Column(String, nullable=False)  # "buy" or "sell"
    total_value = Column(Float, nullable=True)
    status = Column(String, nullable=False, default="completed")
    order_reference = Column(String, unique=True, nullable=True)
    idempotency_key = Column(String, nullable=True)
    realized_profit = Column(Float, nullable=False, default=0.0)
    timestamp = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="trades")
    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key", name="uq_trade_user_idempotency"),
    )


class Wallet(Base):
    __tablename__ = "wallets"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    available_cash = Column(Float, nullable=False, default=100000.0)
    total_added = Column(Float, nullable=False, default=0.0)
    total_spent = Column(Float, nullable=False, default=0.0)
    initial_grant_received = Column(Boolean, nullable=False, default=False)
    initial_grant_at = Column(DateTime, nullable=True)
    user = relationship("User", back_populates="wallet")


class WalletTransaction(Base):
    __tablename__ = "wallet_transactions"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    amount = Column(Float, nullable=False)
    transaction_type = Column(String, nullable=False)
    symbol = Column(String, nullable=True)
    quantity = Column(Integer, nullable=True)
    price = Column(Float, nullable=True)
    balance_after = Column(Float, nullable=False)
    reference = Column(String, unique=True, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)


class WalletPayment(Base):
    __tablename__ = "wallet_payments"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    gateway_order_id = Column(String, unique=True, nullable=True)
    gateway_payment_id = Column(String, unique=True, nullable=True)
    amount_paise = Column(Integer, nullable=False)
    currency = Column(String, nullable=False, default="INR")
    status = Column(String, nullable=False, default="creating")
    idempotency_key = Column(String, nullable=False)
    failure_reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    confirmed_at = Column(DateTime, nullable=True)
    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key", name="uq_payment_user_idempotency"),
    )


class PaymentWebhookEvent(Base):
    __tablename__ = "payment_webhook_events"
    event_id = Column(String, primary_key=True)
    event_type = Column(String, nullable=False)
    payment_id = Column(Integer, ForeignKey("wallet_payments.id"), nullable=True)
    processing_status = Column(String, nullable=False, default="received")
    received_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    processed_at = Column(DateTime, nullable=True)


class Holding(Base):
    __tablename__ = "holdings"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    symbol = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False, default=0)
    cost_basis = Column(Float, nullable=False, default=0.0)
    sector = Column(String, nullable=True)
    __table_args__ = (UniqueConstraint("user_id", "symbol", name="uq_holding_user_symbol"),)


class Watchlist(Base):
    __tablename__ = "watchlists"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    symbol = Column(String, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    __table_args__ = (UniqueConstraint("user_id", "symbol", name="uq_watchlist_user_symbol"),)


class MarketInstrument(Base):
    __tablename__ = "market_instruments"
    symbol = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    sector = Column(String, nullable=False)
    base_price = Column(Float, nullable=False)
    current_price = Column(Float, nullable=False)
    previous_close = Column(Float, nullable=True)
    change = Column(Float, nullable=True)
    percent_change = Column(Float, nullable=True)
    volume = Column(Integer, nullable=False, default=0)
    exchange = Column(String, nullable=False, default="NSE")
    series = Column(String, nullable=False, default="EQ")
    trading_eligible = Column(Boolean, nullable=False, default=True)
    price_source = Column(String, nullable=False, default="SIMULATED")
    stock_master_source = Column(String, nullable=False, default="legacy_seed")
    source_updated_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow)
    isin = Column(String(12), nullable=True)
    reference_close = Column(Float, nullable=True)
    reference_close_at = Column(DateTime, nullable=True)
    reference_market_cap = Column(Float, nullable=True)
    shares_outstanding = Column(Float, nullable=True)
    reference_status = Column(String, nullable=True)
    reference_updated_at = Column(DateTime, nullable=True)
    simulated_market_cap = Column(Float, nullable=True)
    market_momentum = Column(Float, nullable=False, default=0.0)
    last_price_updated_at = Column(DateTime, nullable=True)


class StockIndexMembership(Base):
    __tablename__ = "stock_index_memberships"
    id = Column(Integer, primary_key=True)
    symbol = Column(String, ForeignKey("market_instruments.symbol"), nullable=False)
    index_code = Column(String, nullable=False)
    __table_args__ = (
        UniqueConstraint("symbol", "index_code", name="uq_stock_index_membership"),
    )


class MarketCandle(Base):
    __tablename__ = "market_candles"
    id = Column(Integer, primary_key=True)
    symbol = Column(String, nullable=False, index=True)
    timeframe = Column(String, nullable=False, default="1D")
    timestamp = Column(DateTime, nullable=False, index=True)
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(Integer, nullable=False)


class MarketState(Base):
    __tablename__ = "market_engine_state"
    id = Column(Integer, primary_key=True)
    regime = Column(String, nullable=False, default="neutral")
    cycle_interval_seconds = Column(Integer, nullable=False, default=5)
    market_momentum = Column(Float, nullable=False, default=0.0)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    reference_sync_last_at = Column(DateTime, nullable=True)
    reference_sync_last_attempt_at = Column(DateTime, nullable=True)
    last_candle_aggregation_at = Column(DateTime, nullable=True)


class MarketCycle(Base):
    __tablename__ = "market_engine_cycles"
    cycle_id = Column(String(64), primary_key=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    regime = Column(String, nullable=False)
    market_return = Column(Float, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class MarketEvent(Base):
    __tablename__ = "market_engine_events"
    event_id = Column(String(36), primary_key=True)
    event_type = Column(String, nullable=False)
    scope = Column(String, nullable=False)
    symbol = Column(String, nullable=True)
    sector = Column(String, nullable=True)
    direction = Column(Integer, nullable=False)
    magnitude = Column(Float, nullable=False)
    sensitivity = Column(Float, nullable=False, default=1.0)
    starts_at = Column(DateTime, nullable=False)
    expires_at = Column(DateTime, nullable=False, index=True)
    status = Column(String, nullable=False, default="active")


class MarketEventApplication(Base):
    __tablename__ = "market_engine_event_applications"
    event_id = Column(
        String(36),
        ForeignKey("market_engine_events.event_id", ondelete="CASCADE"),
        primary_key=True,
    )
    cycle_id = Column(
        String(64),
        ForeignKey("market_engine_cycles.cycle_id", ondelete="CASCADE"),
        primary_key=True,
    )
    applied_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class MarketEngineLease(Base):
    __tablename__ = "market_engine_leases"
    lease_name = Column(String(64), primary_key=True)
    owner_id = Column(String(36), nullable=True)
    expires_at = Column(DateTime, nullable=False)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class MarketEngineLeaseHeartbeat(Base):
    __tablename__ = "market_engine_lease_heartbeats"
    lease_name = Column(
        String(64),
        ForeignKey("market_engine_leases.lease_name", ondelete="CASCADE"),
        primary_key=True,
    )
    owner_id = Column(String(36), nullable=True)
    expires_at = Column(DateTime, nullable=False)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class LearningModule(Base):
    __tablename__ = "learning_modules"
    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    difficulty = Column(String, nullable=False)
    estimated_minutes = Column(Integer, nullable=False)
    takeaway = Column(Text, nullable=False)
    lessons = Column(JSON, nullable=False)


class LearningProgress(Base):
    __tablename__ = "learning_progress"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    module_id = Column(Integer, ForeignKey("learning_modules.id"), nullable=False)
    completed_lesson_ids = Column(JSON, nullable=False, default=list)
    percent_complete = Column(Float, nullable=False, default=0.0)
    completed = Column(Boolean, nullable=False, default=False)
    completed_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow)
    __table_args__ = (UniqueConstraint("user_id", "module_id", name="uq_learning_user_module"),)


class Achievement(Base):
    __tablename__ = "achievements"
    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String, nullable=False)
    rarity = Column(String, nullable=False)
    points = Column(Integer, nullable=False)
    icon = Column(String, nullable=True)


class UserAchievement(Base):
    __tablename__ = "user_achievements"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    achievement_id = Column(String, ForeignKey("achievements.id"), nullable=False)
    progress = Column(Float, nullable=False, default=0.0)
    unlocked = Column(Boolean, nullable=False, default=False)
    unlocked_at = Column(DateTime, nullable=True)
    __table_args__ = (UniqueConstraint("user_id", "achievement_id", name="uq_user_achievement"),)


class PortfolioSnapshot(Base):
    __tablename__ = "portfolio_snapshots"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    total_value = Column(Float, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)


class UserActivity(Base):
    __tablename__ = "user_activity"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    event_type = Column(String, nullable=False)
    event_date = Column(String, nullable=False)
    data = Column(JSON, nullable=True)


class TradingBot(Base):
    __tablename__ = "trading_bots"
    id = Column(Integer, primary_key=True)
    bot_key = Column(String, unique=True, nullable=False)
    username = Column(String, unique=True, nullable=False)
    display_name = Column(String, nullable=False)
    avatar = Column(String, nullable=False)
    personality = Column(String, nullable=False)
    starting_cash = Column(Float, nullable=False, default=100000.0)
    available_cash = Column(Float, nullable=False)


class BotHolding(Base):
    __tablename__ = "bot_holdings"
    id = Column(Integer, primary_key=True)
    bot_id = Column(Integer, ForeignKey("trading_bots.id"), nullable=False)
    symbol = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False)
    cost_basis = Column(Float, nullable=False)
    __table_args__ = (UniqueConstraint("bot_id", "symbol", name="uq_bot_symbol"),)


class BotTrade(Base):
    __tablename__ = "bot_trades"
    id = Column(Integer, primary_key=True)
    bot_id = Column(Integer, ForeignKey("trading_bots.id"), nullable=False)
    symbol = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False)
    price = Column(Float, nullable=False)
    trade_type = Column(String, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)


class BotCycle(Base):
    __tablename__ = "bot_cycles"
    id = Column(Integer, primary_key=True)
    cycle_key = Column(String, unique=True, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
