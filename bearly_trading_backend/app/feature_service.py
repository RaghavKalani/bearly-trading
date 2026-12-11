from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app import models
from app.feature_data import STOCKS, PERSONALITIES, LEARNING_MODULES, _price
from app.achievement_data import ACHIEVEMENTS


def seed_database(db: Session):
    for code, name, description, category, rarity, points in ACHIEVEMENTS:
        if not db.query(models.Achievement).filter_by(id=code).first():
            db.add(models.Achievement(id=code, name=name, description=description,
                                      category=category, rarity=rarity, points=points,
                                      icon=f"{category.lower().replace(' ', '-')}-{code}"))
    for module_id, (title, description, difficulty, minutes, takeaway, lessons) in enumerate(LEARNING_MODULES, 1):
        module = db.query(models.LearningModule).filter_by(id=module_id).first()
        lesson_json = [{"id": f"{module_id}-{lesson_id}", "title": lesson_title, "content": lesson_content}
                       for lesson_id, (lesson_title, lesson_content) in enumerate(lessons, 1)]
        if not module:
            db.add(models.LearningModule(id=module_id, title=title, description=description,
                                         difficulty=difficulty, estimated_minutes=minutes,
                                         takeaway=takeaway, lessons=lesson_json))
    for index, (symbol, name, sector, base) in enumerate(STOCKS):
        instrument = db.query(models.MarketInstrument).filter_by(symbol=symbol).first()
        current = _price(symbol, index, 365)
        previous_close = _price(symbol, index, 364)
        if not instrument:
            db.add(models.MarketInstrument(symbol=symbol, name=name, sector=sector,
                                           base_price=base, current_price=current,
                                           previous_close=previous_close,
                                           change=round(current - previous_close, 2),
                                           percent_change=round((current - previous_close) * 100 / previous_close, 2),
                                           volume=100000 + index * 13700,
                                           exchange="NSE", series="EQ",
                                           trading_eligible=True, price_source="SIMULATED",
                                           source_updated_at=datetime.utcnow()))
        else:
            if instrument.current_price <= 0:
                instrument.current_price = current
            instrument.previous_close = previous_close
            instrument.change = round(instrument.current_price - previous_close, 2)
            instrument.percent_change = round(instrument.change * 100 / previous_close, 2)
            instrument.price_source = "SIMULATED"
        for candle_index in range(365):
            timestamp = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=364-candle_index)
            exists = db.query(models.MarketCandle).filter_by(
                symbol=symbol, timeframe="1D", timestamp=timestamp
            ).first()
            if not exists:
                close = _price(symbol, index, candle_index)
                open_price = _price(symbol, index, candle_index - 1)
                high = round(max(open_price, close) * (1.003 + (index % 3) * 0.001), 2)
                low = round(min(open_price, close) * (0.997 - (index % 3) * 0.001), 2)
                db.add(models.MarketCandle(symbol=symbol, timeframe="1D", timestamp=timestamp,
                                           open=open_price, high=high, low=low, close=close,
                                           volume=90000 + ((candle_index * 7919 + index * 101) % 400000)))
    db.flush()
    for bot_index in range(99):
        bot_key = f"bot-{bot_index + 1:03d}"
        bot = db.query(models.TradingBot).filter_by(bot_key=bot_key).first()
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
            remaining_cash = bot.starting_cash
            for holding_index in range(2 + bot_index % 4):
                stock = STOCKS[(bot_index * 3 + holding_index) % len(STOCKS)]
                instrument = db.query(models.MarketInstrument).filter_by(symbol=stock[0]).first()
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
