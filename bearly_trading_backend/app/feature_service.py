from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app import models
from app.feature_data import STOCKS, PERSONALITIES, LEARNING_MODULES, _price
from app.achievement_data import ACHIEVEMENTS


def seed_database(db: Session):
    candle_date = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    stock_symbols = [symbol for symbol, _, _, _ in STOCKS]
    achievements_by_id = {
        achievement.id: achievement
        for achievement in db.query(models.Achievement).all()
    }
    modules_by_id = {
        module.id: module
        for module in db.query(models.LearningModule).all()
    }
    instruments_by_symbol = {
        instrument.symbol: instrument
        for instrument in db.query(models.MarketInstrument).all()
    }
    bots_by_key = {
        bot.bot_key: bot
        for bot in db.query(models.TradingBot).all()
    }
    existing_candles = {
        (symbol, timestamp)
        for symbol, timestamp in db.query(
            models.MarketCandle.symbol,
            models.MarketCandle.timestamp,
        ).filter(
            models.MarketCandle.symbol.in_(stock_symbols),
            models.MarketCandle.timeframe == "1D",
            models.MarketCandle.timestamp >= candle_date - timedelta(days=364),
            models.MarketCandle.timestamp <= candle_date,
        ).all()
    }

    for code, name, description, category, rarity, points in ACHIEVEMENTS:
        achievement = achievements_by_id.get(code)
        if not achievement:
            achievement = models.Achievement(
                id=code,
                name=name,
                description=description,
                category=category,
                rarity=rarity,
                points=points,
                icon=f"{category.lower().replace(' ', '-')}-{code}",
            )
            db.add(achievement)
            achievements_by_id[code] = achievement
        else:
            achievement.name = name
            achievement.description = description
            achievement.category = category
            achievement.rarity = rarity
            achievement.points = points
            achievement.icon = f"{category.lower().replace(' ', '-')}-{code}"
    for module_id, (title, description, difficulty, minutes, takeaway, lessons) in enumerate(LEARNING_MODULES, 1):
        module = modules_by_id.get(module_id)
        lesson_json = [{"id": f"{module_id}-{lesson_id}", "title": lesson_title, "content": lesson_content}
                       for lesson_id, (lesson_title, lesson_content) in enumerate(lessons, 1)]
        if not module:
            db.add(models.LearningModule(id=module_id, title=title, description=description,
                                         difficulty=difficulty, estimated_minutes=minutes,
                                         takeaway=takeaway, lessons=lesson_json))
    for index, (symbol, name, sector, base) in enumerate(STOCKS):
        instrument = instruments_by_symbol.get(symbol)
        current = _price(symbol, index, 365)
        previous_close = _price(symbol, index, 364)
        if not instrument:
            instrument = models.MarketInstrument(
                symbol=symbol,
                name=name,
                sector=sector,
                base_price=base,
                current_price=current,
                previous_close=previous_close,
                change=round(current - previous_close, 2),
                percent_change=round((current - previous_close) * 100 / previous_close, 2),
                volume=100000 + index * 13700,
                exchange="NSE",
                series="EQ",
                trading_eligible=True,
                price_source="SIMULATED",
                source_updated_at=datetime.utcnow(),
            )
            db.add(instrument)
            instruments_by_symbol[symbol] = instrument
        else:
            if instrument.current_price <= 0:
                instrument.current_price = current
            instrument.previous_close = previous_close
            instrument.change = round(instrument.current_price - previous_close, 2)
            instrument.percent_change = round(instrument.change * 100 / previous_close, 2)
            instrument.price_source = "SIMULATED"
        for candle_index in range(365):
            timestamp = candle_date - timedelta(days=364 - candle_index)
            if (symbol, timestamp) not in existing_candles:
                close = _price(symbol, index, candle_index)
                open_price = _price(symbol, index, candle_index - 1)
                high = round(max(open_price, close) * (1.003 + (index % 3) * 0.001), 2)
                low = round(min(open_price, close) * (0.997 - (index % 3) * 0.001), 2)
                db.add(models.MarketCandle(symbol=symbol, timeframe="1D", timestamp=timestamp,
                                           open=open_price, high=high, low=low, close=close,
                                           volume=90000 + ((candle_index * 7919 + index * 101) % 400000)))
                existing_candles.add((symbol, timestamp))
    db.flush()
    for bot_index in range(99):
        bot_key = f"bot-{bot_index + 1:03d}"
        bot = bots_by_key.get(bot_key)
        if not bot:
            personality = PERSONALITIES[bot_index % len(PERSONALITIES)]
            bot = models.TradingBot(
                bot_key=bot_key,
                username=f"BearBot_{bot_index + 1:03d}",
                display_name=f"BearBot {bot_index + 1}",
                avatar=f"/avatars/bot-{(bot_index % 10) + 1}.png",
                personality=personality,
                starting_cash=100000.0,
                available_cash=100000.0,
            )
            db.add(bot)
            db.flush()
            bots_by_key[bot_key] = bot
            remaining_cash = bot.starting_cash
            for holding_index in range(2 + bot_index % 4):
                stock = STOCKS[(bot_index * 3 + holding_index) % len(STOCKS)]
                instrument = instruments_by_symbol[stock[0]]
                desired_quantity = 5 + ((bot_index + holding_index) % 20)
                quantity = min(
                    desired_quantity,
                    int(remaining_cash // instrument.current_price),
                )
                if quantity <= 0:
                    continue
                remaining_cash = round(
                    remaining_cash - quantity * instrument.current_price,
                    2,
                )
                db.add(models.BotHolding(bot_id=bot.id, symbol=stock[0],
                                         quantity=quantity, cost_basis=instrument.current_price))
            bot.available_cash = remaining_cash
    db.commit()
