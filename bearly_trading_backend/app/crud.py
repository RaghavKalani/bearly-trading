from sqlalchemy.orm import Session
from app import models, schemas
from fastapi import HTTPException
import yfinance as yf
from datetime import datetime, timedelta

def initialize_user(db: Session, user):
    wallet = db.query(models.Wallet).filter_by(user_id=user.id).first()
    if wallet:
        return wallet
    wallet = models.Wallet(user_id=user.id, available_cash=100000.0, total_added=0.0,
                           total_spent=0.0, initial_grant_received=True,
                           initial_grant_at=datetime.utcnow())
    db.add(wallet)
    db.flush()
    db.add(models.WalletTransaction(
        user_id=user.id, amount=100000.0, transaction_type="initial_grant",
        balance_after=100000.0, reference=f"initial-grant-{user.id}",
    ))
    ensure_user_achievements(db, user.id)
    return wallet

def ensure_user_achievements(db: Session, user_id: int):
    achievement_ids = {
        row[0] for row in db.query(models.Achievement.id).all()
    }
    existing_ids = {
        row[0]
        for row in db.query(models.UserAchievement.achievement_id)
        .filter_by(user_id=user_id)
        .all()
    }
    for achievement_id in achievement_ids - existing_ids:
        db.add(models.UserAchievement(
            user_id=user_id,
            achievement_id=achievement_id,
        ))

def get_market_price(db: Session, symbol: str):
    instrument = db.query(models.MarketInstrument).filter_by(symbol=symbol.upper()).first()
    if not instrument:
        raise HTTPException(status_code=404, detail="Unknown simulated stock symbol")
    return float(instrument.current_price)


def _simulated_daily_baseline(db: Session, symbol: str, now=None):
    now = now or datetime.utcnow()
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    current_day = (
        db.query(models.MarketCandle)
        .filter(
            models.MarketCandle.symbol == symbol,
            models.MarketCandle.timeframe == "1D_SIM",
            models.MarketCandle.timestamp >= day_start,
            models.MarketCandle.timestamp <= now,
        )
        .order_by(models.MarketCandle.timestamp.desc())
        .first()
    )
    if current_day:
        return current_day.open

    previous_day_start = day_start - timedelta(days=1)
    previous_day = (
        db.query(models.MarketCandle)
        .filter(
            models.MarketCandle.symbol == symbol,
            models.MarketCandle.timeframe == "1D_SIM",
            models.MarketCandle.timestamp >= previous_day_start,
            models.MarketCandle.timestamp < day_start,
        )
        .order_by(models.MarketCandle.timestamp.desc())
        .first()
    )
    return previous_day.close if previous_day else None


def snapshot_portfolio(db: Session, user_id: int):
    wallet = db.query(models.Wallet).filter_by(user_id=user_id).first()
    value = wallet.available_cash if wallet else 0.0
    for holding in db.query(models.Holding).filter_by(user_id=user_id).all():
        value += holding.quantity * get_market_price(db, holding.symbol)
    db.add(models.PortfolioSnapshot(user_id=user_id, total_value=round(value, 2)))
    return value

def execute_trade(db: Session, user_id: int, trade: schemas.TradeCreate):
    symbol = trade.symbol.strip().upper()
    side = trade.trade_type.lower()
    if side not in ("buy", "sell"):
        raise HTTPException(status_code=400, detail="trade_type must be buy or sell")
    if not isinstance(trade.quantity, int) or isinstance(trade.quantity, bool) or trade.quantity <= 0:
        raise HTTPException(status_code=400, detail="quantity must be a positive whole number")
    if trade.order_type.lower() not in ("market", "limit"):
        raise HTTPException(status_code=400, detail="order_type must be market or limit")
    if trade.order_type.lower() == "limit" and (trade.limit_price is None or trade.limit_price <= 0):
        raise HTTPException(status_code=400, detail="A positive limit_price is required")

    instrument = (
        db.query(models.MarketInstrument)
        .filter_by(symbol=symbol)
        .with_for_update()
        .first()
    )
    if not instrument:
        raise HTTPException(status_code=404, detail="Unknown stock symbol.")
    if not instrument.trading_eligible:
        raise HTTPException(status_code=400, detail="This security is not eligible for simulated trading.")

    wallet = db.query(models.Wallet).filter_by(user_id=user_id).first()
    if not wallet:
        user = db.query(models.User).filter_by(id=user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        wallet = initialize_user(db, user)
    if trade.idempotency_key:
        existing = db.query(models.Trade).filter_by(
            user_id=user_id, idempotency_key=trade.idempotency_key
        ).first()
        if existing:
            if (
                existing.symbol != symbol
                or existing.trade_type != side
                or existing.quantity != trade.quantity
            ):
                raise HTTPException(
                    status_code=409,
                    detail="Idempotency key was already used for a different order.",
                )
            return existing

    price = get_market_price(db, symbol)
    if trade.order_type.lower() == "limit":
        if side == "buy" and price > trade.limit_price:
            raise HTTPException(status_code=400, detail="Limit buy price is below the simulated market price")
        if side == "sell" and price < trade.limit_price:
            raise HTTPException(status_code=400, detail="Limit sell price is above the simulated market price")
    total = round(price * trade.quantity, 2)

    try:
        if side == "buy":
            if total > wallet.available_cash:
                raise HTTPException(status_code=400, detail="Insufficient virtual cash")
            holding = db.query(models.Holding).filter_by(user_id=user_id, symbol=symbol).first()
            if holding:
                old_cost = holding.cost_basis * holding.quantity
                holding.quantity += trade.quantity
                holding.cost_basis = (old_cost + total) / holding.quantity
            else:
                holding = models.Holding(user_id=user_id, symbol=symbol, quantity=trade.quantity,
                                         cost_basis=price, sector=instrument.sector)
                db.add(holding)
            wallet.available_cash = round(wallet.available_cash - total, 2)
            wallet.total_spent = round(wallet.total_spent + total, 2)
            new_trade = models.Trade(user_id=user_id, symbol=symbol, quantity=trade.quantity,
                                     price=price, total_value=total, trade_type="buy",
                                     status="completed", idempotency_key=trade.idempotency_key)
        else:
            holding = db.query(models.Holding).filter_by(user_id=user_id, symbol=symbol).first()
            if not holding or holding.quantity < trade.quantity:
                raise HTTPException(status_code=400, detail="Not enough shares to sell")
            realized = round((price - holding.cost_basis) * trade.quantity, 2)
            holding.quantity -= trade.quantity
            if holding.quantity == 0:
                db.delete(holding)
            wallet.available_cash = round(wallet.available_cash + total, 2)
            new_trade = models.Trade(user_id=user_id, symbol=symbol, quantity=trade.quantity,
                                     price=price, total_value=total, trade_type="sell",
                                     status="completed", idempotency_key=trade.idempotency_key,
                                     realized_profit=realized)
        db.add(new_trade)
        db.flush()
        new_trade.order_reference = f"trade-{new_trade.id}"
        db.add(models.WalletTransaction(
            user_id=user_id, amount=total if side == "sell" else -total,
            transaction_type=f"stock_{side}", symbol=symbol, quantity=trade.quantity,
            price=price, balance_after=wallet.available_cash,
            reference=f"trade-{new_trade.id}",
        ))
        snapshot_portfolio(db, user_id)
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        if trade.idempotency_key:
            existing = db.query(models.Trade).filter_by(
                user_id=user_id, idempotency_key=trade.idempotency_key
            ).first()
            if existing and existing.symbol == symbol and existing.trade_type == side and existing.quantity == trade.quantity:
                return existing
        raise HTTPException(status_code=409, detail="This order was processed concurrently. Refresh trade history.")
    evaluate_achievements(db, user_id)
    db.commit()
    db.refresh(new_trade)
    return new_trade

def get_trade_history(db: Session, user_id: int, side=None, symbol=None, start_date=None, end_date=None):
    query = db.query(models.Trade).filter(models.Trade.user_id == user_id)
    if side and side.lower() in {"buy", "sell"}:
        query = query.filter(models.Trade.trade_type == side.lower())
    if symbol:
        query = query.filter(models.Trade.symbol == symbol.strip().upper())
    if start_date:
        query = query.filter(models.Trade.timestamp >= start_date)
    if end_date:
        query = query.filter(models.Trade.timestamp < end_date)
    trades = query.order_by(models.Trade.timestamp.desc(), models.Trade.id.desc()).all()
    symbols = {trade.symbol for trade in trades}
    names = {}
    if symbols:
        names = dict(
            db.query(
            models.MarketInstrument.symbol,
            models.MarketInstrument.name,
            ).filter(models.MarketInstrument.symbol.in_(symbols)).all()
        )
    return [
        {
            "id": trade.id,
            "symbol": trade.symbol,
            "name": names.get(trade.symbol, trade.symbol),
            "side": trade.trade_type,
            "trade_type": trade.trade_type,
            "quantity": trade.quantity,
            "price": trade.price,
            "total_value": trade.total_value or round(trade.quantity * trade.price, 2),
            "realized_profit": trade.realized_profit,
            "timestamp": trade.timestamp.isoformat(),
            "status": trade.status,
            "order_reference": trade.order_reference or f"trade-{trade.id}",
        }
        for trade in trades
    ]

def top_up_wallet(db: Session, user_id: int, amount: float, reference: str = None):
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        raise HTTPException(status_code=400, detail="amount must be a positive number")
    amount = round(float(amount), 2)
    if amount <= 0 or amount > 1e12:
        raise HTTPException(status_code=400, detail="amount must be positive and valid")
    wallet = db.query(models.Wallet).filter_by(user_id=user_id).first()
    if not wallet:
        user = db.query(models.User).filter_by(id=user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        wallet = initialize_user(db, user)
    if reference:
        existing = db.query(models.WalletTransaction).filter_by(user_id=user_id, reference=reference).first()
        if existing:
            return {"idempotent": True, "available_cash": wallet.available_cash,
                    "total_added": wallet.total_added, "initial_grant_received": wallet.initial_grant_received}
    try:
        wallet.available_cash = round(wallet.available_cash + amount, 2)
        wallet.total_added = round(wallet.total_added + amount, 2)
        db.add(models.WalletTransaction(
            user_id=user_id, amount=amount, transaction_type="top_up",
            balance_after=wallet.available_cash, reference=reference or f"topup-{secrets.token_hex(12)}",
        ))
        snapshot_portfolio(db, user_id)
        evaluate_achievements(db, user_id)
        db.commit()
        db.refresh(wallet)
    except Exception:
        db.rollback()
        raise
    return {"available_cash": wallet.available_cash, "total_added": wallet.total_added,
            "initial_grant_received": wallet.initial_grant_received,
            "transaction_type": "top_up", "amount": amount,
            "message": "Virtual money added successfully"}

def get_wallet(db: Session, user_id: int):
    wallet = db.query(models.Wallet).filter_by(user_id=user_id).first()
    if not wallet:
        user = db.query(models.User).filter_by(id=user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        wallet = initialize_user(db, user)
        db.commit()
    portfolio_value = get_portfolio_value(db, user_id)
    holdings_value = round(portfolio_value - wallet.available_cash, 2)
    realized = sum(t.realized_profit for t in db.query(models.Trade).filter_by(
        user_id=user_id, trade_type="sell").all())
    total_profit_loss = round(portfolio_value - 100000.0 - wallet.total_added, 2)

    now = datetime.utcnow()
    today = now.date()
    today_sells = db.query(models.Trade).filter(
        models.Trade.user_id == user_id,
        models.Trade.trade_type == "sell",
    ).all()
    today_realized = sum(
        trade.realized_profit
        for trade in today_sells
        if trade.timestamp and trade.timestamp.date() == today
    )
    held_shares = db.query(models.Holding).filter_by(user_id=user_id).all()
    held_daily_change = 0.0
    daily_change_available = bool(held_shares)
    if held_shares:
        for holding in held_shares:
            baseline = _simulated_daily_baseline(db, holding.symbol, now)
            if baseline is None:
                daily_change_available = False
                break
            current_price = get_market_price(db, holding.symbol)
            held_daily_change += holding.quantity * (current_price - baseline)
    if held_shares:
        daily_profit_loss = (
            round(held_daily_change + today_realized, 2)
            if daily_change_available
            else None
        )
    elif today_sells:
        daily_profit_loss = round(today_realized, 2)
    else:
        daily_profit_loss = None
    return {
        "user_id": user_id,
        "available_cash": round(wallet.available_cash, 2),
        "total_added": round(wallet.total_added, 2),
        "total_spent": round(wallet.total_spent, 2),
        "holdings_value": holdings_value,
        "portfolio_value": round(portfolio_value, 2),
        "realized_profit_loss": round(realized, 2),
        "total_profit_loss": total_profit_loss,
        "daily_profit_loss": daily_profit_loss,
        "initial_grant_received": wallet.initial_grant_received,
        "initial_grant_amount": 100000.0,
        "currency": "COINS",
        "label": "Virtual in-app simulation units"
    }

def get_wallet_transactions(db: Session, user_id: int):
    rows = db.query(models.WalletTransaction).filter_by(user_id=user_id).order_by(
        models.WalletTransaction.timestamp.desc()).all()
    return [
        {"id": r.id, "timestamp": r.timestamp.isoformat(), "amount": r.amount,
         "transaction_type": r.transaction_type, "symbol": r.symbol,
         "quantity": r.quantity, "price": r.price, "balance_after": r.balance_after}
        for r in rows
    ]


def get_portfolio(db: Session, user_id: int):
    result = []
    for holding in db.query(models.Holding).filter_by(user_id=user_id).all():
        price = get_market_price(db, holding.symbol)
        cost_basis = round(holding.cost_basis, 2)
        unrealized = round((price - cost_basis) * holding.quantity, 2)
        result.append(schemas.PortfolioItem(
            symbol=holding.symbol,
            quantity=holding.quantity,
            current_price=price,
            total_value=round(holding.quantity * price, 2),
            cost_basis=cost_basis,
            unrealized_profit_loss=unrealized
        ))
    return result

def get_portfolio_value(db: Session, user_id: int):
    wallet = db.query(models.Wallet).filter_by(user_id=user_id).first()
    value = wallet.available_cash if wallet else 0.0
    for holding in db.query(models.Holding).filter_by(user_id=user_id).all():
        value += holding.quantity * get_market_price(db, holding.symbol)
    return round(value, 2)

def record_activity(db: Session, user_id: int, event_type: str, data=None):
    today = datetime.utcnow().date().isoformat()
    db.add(models.UserActivity(user_id=user_id, event_type=event_type,
                               event_date=today, data=data or {}))

def _unlock_single_achievement(db: Session, user_id: int, achievement_id: str):
    row = db.query(models.UserAchievement).filter_by(
        user_id=user_id, achievement_id=achievement_id
    ).first()
    if not row or row.unlocked:
        return []
    row.unlocked = True
    row.unlocked_at = datetime.utcnow()
    row.progress = 100.0
    definition = db.query(models.Achievement).filter_by(id=achievement_id).first()
    if not definition:
        return []
    return [{
        "id": definition.id,
        "name": definition.name,
        "description": definition.description,
        "category": definition.category,
        "rarity": definition.rarity,
        "points": definition.points,
        "icon": definition.icon,
        "progress": 100.0,
        "unlocked": True,
        "unlocked_at": row.unlocked_at.isoformat(),
    }]

def get_user_achievements(db: Session, user_id: int):
    ensure_user_achievements(db, user_id)
    evaluate_achievements(db, user_id)
    db.commit()
    rows = db.query(models.UserAchievement).filter_by(user_id=user_id).all()
    progress_by_id = {row.achievement_id: row for row in rows}
    definitions = db.query(models.Achievement).order_by(models.Achievement.id).all()
    items = []
    unlocked_count = 0
    points = 0
    for definition in definitions:
        row = progress_by_id[definition.id]
        if row.unlocked:
            unlocked_count += 1
            points += definition.points
        items.append({
            "id": definition.id, "name": definition.name,
            "description": definition.description, "category": definition.category,
            "rarity": definition.rarity, "points": definition.points,
            "icon": definition.icon, "progress": row.progress,
            "unlocked": row.unlocked,
            "unlocked_at": row.unlocked_at.isoformat() if row.unlocked_at else None,
        })
    total = len(definitions)
    return {"unlocked": unlocked_count, "total": total,
            "completion_percent": round(unlocked_count * 100.0 / total, 2) if total else 0.0,
            "achievement_points": points, "achievements": items}

def evaluate_achievements(db: Session, user_id: int):
    ensure_user_achievements(db, user_id)
    wallet = db.query(models.Wallet).filter_by(user_id=user_id).first()
    trades = db.query(models.Trade).filter_by(user_id=user_id).all()
    holds = db.query(models.Holding).filter_by(user_id=user_id).all()
    completed_modules = db.query(models.LearningProgress).filter_by(
        user_id=user_id, completed=True
    ).count()
    watch_count = db.query(models.Watchlist).filter_by(user_id=user_id).count()
    wallet_count = db.query(models.WalletTransaction).filter_by(user_id=user_id).count()
    topup_total = sum(r.amount for r in db.query(models.WalletTransaction).filter_by(
        user_id=user_id, transaction_type="top_up").all())
    buys = [t for t in trades if t.trade_type == "buy"]
    sells = [t for t in trades if t.trade_type == "sell"]
    realized = sum(t.realized_profit for t in sells)
    profitable_sells = sum(1 for t in sells if t.realized_profit > 0)
    portfolio = get_portfolio_value(db, user_id)
    sectors = {h.sector for h in holds if h.sector}
    unique_stock_count = len(holds)
    trading_dates = sorted({t.timestamp.date().isoformat() for t in trades})

    unlock = set()
    if trades or wallet:
        unlock.add("A1")
    # Learning milestones
    for code, threshold in [("B1",1),("B2",2),("B3",3),("B4",4),("B5",5),
                            ("B6",6),("B7",7),("B8",8),("B9",9),("B10",10)]:
        if completed_modules >= threshold:
            unlock.add(code)
    # Trades
    if buys: unlock.update(["C1","C3"])
    if sells: unlock.add("C2")
    if any(t.realized_profit > 0 for t in sells): unlock.add("C4")
    if any(t.realized_profit < 0 for t in sells): unlock.add("C5")
    for code, threshold in [("C6",5),("C7",10),("C8",25),("C9",50),("C10",100)]:
        if len(trades) >= threshold: unlock.add(code)
    # Portfolio values
    for code, threshold in [("D1",110000),("D2",150000),("D3",200000),("D4",500000),
                            ("D5",750000),("D6",1000000),("D7",2000000),
                            ("D8",5000000),("D9",10000000),("D10",50000000)]:
        if portfolio >= threshold: unlock.add(code)
    # Realized/unrealized profit
    unrealized = sum(h.quantity * get_market_price(db, h.symbol) - h.quantity * h.cost_basis for h in holds)
    for code, threshold in [("E2",1000),("E3",5000),("E4",10000),("E5",25000),
                            ("E6",50000),("E7",100000),("E8",250000)]:
        if realized >= threshold: unlock.add(code)
    if unrealized >= 10000: unlock.add("E9")
    # Activity
    streak = 1
    longest = 1 if trading_dates else 0
    from datetime import timedelta
    for i in range(1, len(trading_dates)):
        previous = datetime.fromisoformat(trading_dates[i-1]).date()
        current = datetime.fromisoformat(trading_dates[i]).date()
        if current == previous + timedelta(days=1):
            streak += 1
        else:
            streak = 1
        longest = max(longest, streak)
    for code, threshold in [("F1",2),("F2",5),("F3",7),("F4",15),("F5",30)]:
        if longest >= threshold: unlock.add(code)
    if unique_stock_count >= 5: unlock.add("F7")
    if len(sectors) >= 3: unlock.add("F8")
    if len(sectors) >= 5: unlock.add("F9")
    if watch_count >= 10: unlock.add("F10")
    # Wallet
    if topup_total > 0: unlock.add("G1")
    for code, threshold in [("G2",10000),("G3",50000),("G4",100000),
                            ("G5",500000),("G6",1000000)]:
        if topup_total >= threshold: unlock.add(code)
    if wallet_count >= 10: unlock.add("G7")
    if wallet_count >= 25: unlock.add("G8")
    if wallet and wallet.available_cash >= 50000: unlock.add("G9")
    if wallet and wallet.available_cash >= 100000: unlock.add("G10")
    # Special and combined
    if profitable_sells >= 5: unlock.add("I2")
    if profitable_sells >= 10: unlock.add("I3")
    if completed_modules == 10 and len(trades) >= 50: unlock.add("H10")
    if len(trades) >= 20 and completed_modules >= 7: unlock.add("I8")
    if completed_modules == 10:
        unlock.add("I10")
    # Leaderboard
    try:
        leaderboard = get_leaderboard(db)
        rank = next((i + 1 for i, row in enumerate(leaderboard) if not row.get("is_bot") and row["user_id"] == user_id), None)
        if rank:
            if rank <= 50: unlock.add("J1")
            if rank <= 20: unlock.add("J2")
            if rank <= 10: unlock.add("J3")
            if rank <= 3: unlock.add("J4")
            if rank == 1: unlock.add("J5")
    except Exception:
        rank = None

    newly_unlocked = []
    for achievement_id in unlock:
        row = db.query(models.UserAchievement).filter_by(
            user_id=user_id, achievement_id=achievement_id
        ).first()
        if row and not row.unlocked:
            row.unlocked = True
            row.unlocked_at = datetime.utcnow()
            row.progress = 100.0
            definition = db.query(models.Achievement).filter_by(id=achievement_id).first()
            if definition:
                newly_unlocked.append({
                    "id": definition.id,
                    "name": definition.name,
                    "description": definition.description,
                    "category": definition.category,
                    "rarity": definition.rarity,
                    "points": definition.points,
                    "icon": definition.icon,
                    "progress": 100.0,
                    "unlocked": True,
                    "unlocked_at": row.unlocked_at.isoformat(),
                })
    unlocked_count = db.query(models.UserAchievement).filter_by(
        user_id=user_id, unlocked=True
    ).count()
    if unlocked_count >= 75:
        newly_unlocked.extend(_unlock_single_achievement(db, user_id, "J9"))
    if unlocked_count >= 100:
        newly_unlocked.extend(_unlock_single_achievement(db, user_id, "J10"))
    return newly_unlocked

def get_leaderboard(db: Session):
    leaderboard = []
    users = db.query(models.User).all()
    user_ids = [user.id for user in users]
    wallets = {
        wallet.user_id: wallet
        for wallet in db.query(models.Wallet)
        .filter(models.Wallet.user_id.in_(user_ids))
        .all()
    } if user_ids else {}
    holdings_by_user = {}
    user_holdings = (
        db.query(models.Holding)
        .filter(models.Holding.user_id.in_(user_ids))
        .all()
        if user_ids
        else []
    )
    for holding in user_holdings:
        holdings_by_user.setdefault(holding.user_id, []).append(holding)

    bots = db.query(models.TradingBot).order_by(models.TradingBot.id).all()
    bot_ids = [bot.id for bot in bots]
    bot_holdings_by_id = {}
    bot_holdings = (
        db.query(models.BotHolding)
        .filter(models.BotHolding.bot_id.in_(bot_ids))
        .all()
        if bot_ids
        else []
    )
    for holding in bot_holdings:
        bot_holdings_by_id.setdefault(holding.bot_id, []).append(holding)

    symbols = {
        holding.symbol
        for holding in [*user_holdings, *bot_holdings]
    }
    prices = {
        symbol: float(price)
        for symbol, price in db.query(
            models.MarketInstrument.symbol,
            models.MarketInstrument.current_price,
        ).filter(models.MarketInstrument.symbol.in_(symbols)).all()
    } if symbols else {}

    def price_for(symbol):
        if symbol not in prices:
            raise HTTPException(status_code=404, detail="Unknown simulated stock symbol")
        return prices[symbol]

    for user in users:
        wallet = wallets.get(user.id)
        net_worth = wallet.available_cash if wallet else 0.0
        for holding in holdings_by_user.get(user.id, []):
            net_worth += holding.quantity * price_for(holding.symbol)
        starting = 100000.0 + (wallet.total_added if wallet else 0.0)
        profit = net_worth - starting
        leaderboard.append({
            "user_id": user.public_id, "username": user.username, "display_name": user.username,
            "avatar": "/avatars/player.png", "is_bot": False,
            "portfolio_value": round(net_worth, 2), "starting_capital": starting,
            "total_profit_loss": round(profit, 2),
            "percent_return": round(profit * 100.0 / starting, 2),
        })
    for bot in bots:
        value = bot.available_cash
        for holding in bot_holdings_by_id.get(bot.id, []):
            value += holding.quantity * price_for(holding.symbol)
        profit = value - bot.starting_cash
        leaderboard.append({
            "user_id": None, "bot_id": bot.id, "username": bot.username,
            "display_name": bot.display_name, "avatar": bot.avatar,
            "is_bot": True, "personality": bot.personality,
            "portfolio_value": round(value, 2), "starting_capital": bot.starting_cash,
            "total_profit_loss": round(profit, 2),
            "percent_return": round(profit * 100.0 / bot.starting_cash, 2),
        })
    leaderboard.sort(key=lambda x: x["portfolio_value"], reverse=True)
    for rank, row in enumerate(leaderboard, 1):
        row["rank"] = rank
    return leaderboard

def run_bot_cycle(db: Session, cycle_key: str):
    existing = db.query(models.BotCycle).filter_by(cycle_key=cycle_key).first()
    if existing:
        return {"executed": False, "cycle_key": cycle_key, "bots_processed": 99}
    try:
        import hashlib
        seed = int(hashlib.sha256(cycle_key.encode()).hexdigest()[:8], 16)
        instruments = (
            db.query(models.MarketInstrument)
            .filter(models.MarketInstrument.trading_eligible.is_(True))
            .order_by(models.MarketInstrument.symbol)
            .with_for_update()
            .all()
        )
        if not instruments:
            raise HTTPException(status_code=503, detail="No eligible simulated stocks are available.")
        for bot in db.query(models.TradingBot).order_by(models.TradingBot.id).all():
            seed = (1103515245 * seed + 12345) & 0x7fffffff
            instrument = instruments[seed % len(instruments)]
            holding = db.query(models.BotHolding).filter_by(
                bot_id=bot.id, symbol=instrument.symbol
            ).first()
            if seed % 3 == 0:
                if holding and holding.quantity > 0:
                    quantity = min(holding.quantity, 1 + seed % 3)
                    holding.quantity -= quantity
                    bot.available_cash = round(bot.available_cash + quantity * instrument.current_price, 2)
                    if holding.quantity == 0:
                        db.delete(holding)
                    db.add(models.BotTrade(bot_id=bot.id, symbol=instrument.symbol,
                                           quantity=quantity, price=instrument.current_price,
                                           trade_type="sell"))
            else:
                quantity = 1 + (seed % 5)
                cost = quantity * instrument.current_price
                if bot.available_cash >= cost:
                    bot.available_cash = round(bot.available_cash - cost, 2)
                    if holding:
                        old_cost = holding.cost_basis * holding.quantity
                        holding.quantity += quantity
                        holding.cost_basis = (old_cost + cost) / holding.quantity
                    else:
                        db.add(models.BotHolding(bot_id=bot.id, symbol=instrument.symbol,
                                                 quantity=quantity, cost_basis=instrument.current_price))
                    db.add(models.BotTrade(bot_id=bot.id, symbol=instrument.symbol,
                                           quantity=quantity, price=instrument.current_price,
                                           trade_type="buy"))
        db.add(models.BotCycle(cycle_key=cycle_key))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"executed": True, "cycle_key": cycle_key, "bots_processed": 99}
