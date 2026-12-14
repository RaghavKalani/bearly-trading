import atexit
import os
import tempfile
import uuid
from fastapi.testclient import TestClient

_TEST_DATABASE_DIR = tempfile.TemporaryDirectory(prefix="bearly-feature-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DATABASE_DIR.name}/database.sqlite"
from app.main import app
from app.database import engine

atexit.register(engine.dispose)


def test_wallet_learning_market_watchlist_achievements_and_bots():
    with TestClient(app) as client:
        _run_feature_requests(client)


def test_registration_session_csrf_and_logout():
    unique = uuid.uuid4().hex[:8]
    with TestClient(app) as client:
        registration = _register(client, unique)
        assert registration.status_code == 201
        account = registration.json()
        assert account["id"]
        assert "bearly_session=" in registration.headers["set-cookie"]
        assert "httponly" in registration.headers["set-cookie"].lower()

        from app import auth
        from app.database import SessionLocal, engine
        from app.models import AuthSession, User

        db = SessionLocal()
        try:
            user = db.query(User).filter_by(normalized_email=f"auth-{unique}@example.com").one()
            user_id = user.id
            assert user.password_hash.startswith("$argon2id$")
            assert user.hashed_password is None
            session = db.query(AuthSession).filter_by(user_id=user_id).one()
            assert session.token_hash != client.cookies.get("bearly_session")
            session.csrf_token_hash = auth.token_hash("legacy-random-csrf-token")
            db.commit()
        finally:
            db.close()

        current = client.get("/api/auth/me")
        assert current.status_code == 200
        csrf_token = current.json()["csrf_token"]
        assert csrf_token == registration.json()["csrf_token"]
        assert client.get("/api/auth/me").json()["csrf_token"] == csrf_token
        db = SessionLocal()
        try:
            session = db.query(AuthSession).filter_by(user_id=user_id).one()
            assert session.csrf_token_hash == auth.token_hash(csrf_token)
        finally:
            db.close()
        assert client.post("/api/auth/logout").status_code == 403
        assert client.post(
            "/api/auth/logout",
            headers={"X-CSRF-Token": csrf_token},
        ).status_code == 200
        assert client.get("/api/auth/me").status_code == 401


def test_registration_normalizes_email_and_protects_user_data():
    unique = uuid.uuid4().hex[:8]
    with TestClient(app) as client:
        email = f"auth-{unique}@example.com"
        first = _register(client, unique, email=email)
        assert first.status_code == 201
        duplicate = _register(client, f"dup-{unique}", email=email.upper())
        assert duplicate.status_code == 409


def test_user_scoped_routes_reject_another_accounts_internal_id():
    first_client = TestClient(app)
    second_client = TestClient(app)
    with first_client, second_client:
        first = _register(first_client, uuid.uuid4().hex[:8])
        second = _register(second_client, uuid.uuid4().hex[:8])
        assert first.status_code == second.status_code == 201
        assert first_client.get("/wallet/me").status_code == 200

        from app.database import SessionLocal
        from app.models import User

        db = SessionLocal()
        try:
            second_user = db.query(User).filter_by(public_id=second.json()["id"]).one()
            second_internal_id = second_user.id
        finally:
            db.close()
        assert first_client.get(f"/wallet/{second_internal_id}").status_code == 404


def test_legacy_bcrypt_login_upgrades_hash_and_sets_remembered_session():
    import bcrypt

    unique = uuid.uuid4().hex[:8]
    email = f"legacy-{unique}@example.com"
    password = "LegacyPass123!"
    legacy_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    from app.database import SessionLocal
    from app.models import User

    with TestClient(app) as client:
        db = SessionLocal()
        try:
            db.add(User(
                username=f"legacy_{unique}",
                email=email,
                normalized_email=email,
                full_name="Legacy User",
                hashed_password=legacy_hash,
            ))
            db.commit()
        finally:
            db.close()

        response = client.post("/api/auth/login", json={
            "email": email.upper(),
            "password": password,
            "remember_me": True,
        })
        assert response.status_code == 200
        assert "max-age=259" in response.headers["set-cookie"].lower()
        db = SessionLocal()
        try:
            user = db.query(User).filter_by(normalized_email=email).one()
            assert user.password_hash.startswith("$argon2id$")
            assert user.hashed_password is None
        finally:
            db.close()


def test_login_rate_limit_blocks_ninth_failed_attempt():
    email = f"ratelimit-{uuid.uuid4().hex[:8]}@example.com"
    with TestClient(app) as client:
        responses = [
            client.post("/api/auth/login", json={"email": email, "password": "wrong"})
            for _ in range(8)
        ]
        blocked = client.post("/api/auth/login", json={"email": email, "password": "wrong"})
        assert all(response.status_code == 401 for response in responses)
        assert blocked.status_code == 429


def test_razorpay_credit_confirmation_idempotency_failure_and_cancel(monkeypatch):
    from app import payment_service

    monkeypatch.setenv("RAZORPAY_MODE", "test")
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_fixture")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "fixture-secret")
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", "fixture-webhook-secret")
    test_run = uuid.uuid4().hex[:8]
    order_ids = iter([
        f"order-{test_run}-capture",
        f"order-{test_run}-failed",
        f"order-{test_run}-cancel",
        f"order-{test_run}-webhook",
    ])
    provider_payments = {}
    monkeypatch.setattr(
        payment_service,
        "create_order",
        lambda key_id, key_secret, amount, receipt, user_id, payment_id: {
            "id": next(order_ids), "amount": amount, "currency": "INR"
        },
    )
    monkeypatch.setattr(
        payment_service,
        "fetch_payment",
        lambda key_id, key_secret, payment_id: provider_payments[payment_id],
    )

    with TestClient(app) as client:
        unique = uuid.uuid4().hex[:8]
        registration = _register(client, unique, email=f"paytest-{unique}@example.com")
        assert registration.status_code == 201
        csrf_headers = {"X-CSRF-Token": registration.json()["csrf_token"]}
        initial_balance = client.get("/wallet/me").json()["available_cash"]

        def create_order(order_key, amount=10):
            return client.post(
                "/wallet/me/payments/order",
                json={"amount": amount},
                headers={**csrf_headers, "Idempotency-Key": order_key},
            )

        captured_order = create_order("capture-order-001").json()
        captured_payment_id = f"pay-{test_run}-capture"
        provider_payments[captured_payment_id] = {
            "id": captured_payment_id,
            "order_id": captured_order["order_id"],
            "amount": 1000,
            "currency": "INR",
            "status": "captured",
        }
        import hashlib
        import hmac
        signature = hmac.new(
            b"fixture-secret",
            f'{captured_order["order_id"]}|{captured_payment_id}'.encode(),
            hashlib.sha256,
        ).hexdigest()
        verification_payload = {
            "order_id": captured_order["order_id"],
            "payment_id": captured_payment_id,
            "signature": signature,
        }
        first_verification = client.post(
            "/wallet/me/payments/verify",
            json=verification_payload,
            headers=csrf_headers,
        )
        repeated_verification = client.post(
            "/wallet/me/payments/verify",
            json=verification_payload,
            headers=csrf_headers,
        )
        assert first_verification.status_code == repeated_verification.status_code == 200
        assert first_verification.json()["credited"] is True
        assert repeated_verification.json()["idempotent"] is True
        assert client.get("/wallet/me").json()["available_cash"] == initial_balance + 10

        failed_order = create_order("failed-order-001", 20).json()
        failed_payment_id = f"pay-{test_run}-failed"
        provider_payments[failed_payment_id] = {
            "id": failed_payment_id,
            "order_id": failed_order["order_id"],
            "amount": 2000,
            "currency": "INR",
            "status": "failed",
            "error_description": "declined",
        }
        failed_signature = hmac.new(
            b"fixture-secret",
            f'{failed_order["order_id"]}|{failed_payment_id}'.encode(),
            hashlib.sha256,
        ).hexdigest()
        failed_response = client.post(
            "/wallet/me/payments/verify",
            json={
                "order_id": failed_order["order_id"],
                "payment_id": failed_payment_id,
                "signature": failed_signature,
            },
            headers=csrf_headers,
        )
        assert failed_response.status_code == 200
        assert failed_response.json()["credited"] is False
        assert client.get("/wallet/me").json()["available_cash"] == initial_balance + 10

        cancelled_order = create_order("cancel-order-001", 30).json()
        cancelled = client.post(
            "/wallet/me/payments/cancel",
            json={"order_id": cancelled_order["order_id"]},
            headers=csrf_headers,
        )
        assert cancelled.status_code == 200
        assert cancelled.json()["credited"] is False
        assert client.get("/wallet/me").json()["available_cash"] == initial_balance + 10

        webhook_order = create_order("webhook-order-001", 5).json()
        webhook_payment_id = f"pay-{test_run}-webhook"
        payload = {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": webhook_payment_id,
                        "order_id": webhook_order["order_id"],
                        "amount": 500,
                        "currency": "INR",
                        "status": "captured",
                    }
                }
            },
        }
        import json
        raw_body = json.dumps(payload, separators=(",", ":")).encode()
        webhook_signature = hmac.new(
            b"fixture-webhook-secret", raw_body, hashlib.sha256
        ).hexdigest()
        webhook_headers = {
            "X-Razorpay-Signature": webhook_signature,
            "Content-Type": "application/json",
        }
        first_webhook = client.post(
            "/wallet/payments/razorpay/webhook", content=raw_body, headers=webhook_headers
        )
        duplicate_webhook = client.post(
            "/wallet/payments/razorpay/webhook", content=raw_body, headers=webhook_headers
        )
        assert first_webhook.status_code == duplicate_webhook.status_code == 200
        assert duplicate_webhook.json()["duplicate"] is True
        assert client.get("/wallet/me").json()["available_cash"] == initial_balance + 15


def test_constituent_csv_parser_handles_bom_and_index_metadata():
    from app.nse_universe import parse_constituents

    stocks = parse_constituents(
        "\ufeffCompany Name,Industry,Symbol,Series\n"
        "Example Industries,Technology,EXAMPLE,EQ\n"
    )
    assert stocks["EXAMPLE"] == {
        "name": "Example Industries",
        "sector": "Technology",
        "series": "EQ",
    }


def test_daily_portfolio_profit_uses_simulated_candles_after_engine_cycles():
    from datetime import datetime, timedelta
    import sys
    from pathlib import Path

    from app.database import SessionLocal
    from app.models import Holding, MarketCandle, MarketInstrument, User

    repository_root = str(Path(__file__).resolve().parents[1])
    if repository_root not in sys.path:
        sys.path.insert(0, repository_root)

    from market_engine.app.config import EngineSettings, SimulationSettings
    from market_engine.app.engine.runner import MarketEngine
    from market_engine.app.persistence.lease import acquire_lease

    with TestClient(app) as client:
        registration = _register(client, uuid.uuid4().hex[:8])
        assert registration.status_code == 201

        db = SessionLocal()
        try:
            user = db.query(User).filter_by(public_id=registration.json()["id"]).one()
            instrument = db.get(MarketInstrument, "TCS")
            instrument.current_price = 100.0
            instrument.base_price = 100.0
            instrument.market_momentum = 0.1
            db.add(Holding(
                user_id=user.id,
                symbol="TCS",
                quantity=2,
                cost_basis=100.0,
                sector=instrument.sector,
            ))
            legacy_candle = (
                db.query(MarketCandle)
                .filter_by(symbol="TCS", timeframe="1D")
                .order_by(MarketCandle.timestamp.desc())
                .first()
            )
            legacy_candle.close = 1.0
            db.commit()
        finally:
            db.close()

        assert client.get("/wallet/me").json()["daily_profit_loss"] is None

        settings = EngineSettings(
            simulation=SimulationSettings(
                market_volatility=0,
                sector_volatility=0,
                stock_volatility=0,
                momentum_weight=0.5,
                momentum_decay=0,
                mean_reversion_weight=0,
                normal_event_probability=0,
                extreme_event_probability=0,
            )
        )
        market_engine = MarketEngine(settings=settings)
        start = datetime.utcnow().replace(second=0, microsecond=0)
        lease = acquire_lease(engine, SessionLocal, lease_seconds=30)
        assert lease is not None
        try:
            for offset in range(0, 65, 5):
                assert market_engine.run_cycle(
                    start + timedelta(seconds=offset),
                    lease=lease,
                )["executed"]
        finally:
            lease.release()

        db = SessionLocal()
        try:
            instrument = db.get(MarketInstrument, "TCS")
            daily = (
                db.query(MarketCandle)
                .filter_by(symbol="TCS", timeframe="1D_SIM")
                .order_by(MarketCandle.timestamp.desc())
                .first()
            )
            expected_daily_profit = round(
                (instrument.current_price - daily.open) * 2,
                2,
            )
            final_price = instrument.current_price
            assert daily.open == 100.0
        finally:
            db.close()

        wallet = client.get("/wallet/me")
        portfolio = client.get("/portfolio/me")
        assert wallet.status_code == portfolio.status_code == 200
        assert wallet.json()["daily_profit_loss"] == expected_daily_profit
        assert portfolio.json()[0]["current_price"] == final_price
        assert wallet.json()["daily_profit_loss"] != round(
            (final_price - 1.0) * 2,
            2,
        )


def _run_feature_requests(client):
    unique = uuid.uuid4().hex[:8]
    registration = _register(client, unique, email=f"test-{unique}@example.com")
    assert registration.status_code == 201
    csrf_headers = {"X-CSRF-Token": registration.json()["csrf_token"]}

    wallet = client.get("/wallet/me")
    assert wallet.status_code == 200
    assert wallet.json()["available_cash"] == 100000.0
    assert "total_profit_loss" in wallet.json()
    assert "daily_profit_loss" in wallet.json()

    topup = client.post(
        "/wallet/me/topups",
        json={"amount": 5000},
        headers=csrf_headers,
    )
    assert topup.status_code == 410

    buy = client.post("/trading/trade", json={
        "symbol": "TCS", "quantity": 1, "trade_type": "buy", "order_type": "market"
    }, headers=csrf_headers)
    assert buy.status_code == 200
    portfolio = client.get("/portfolio/me")
    assert portfolio.status_code == 200
    assert portfolio.json()
    holding = portfolio.json()[0]
    assert "cost_basis" in holding
    assert "unrealized_profit_loss" in holding
    history = client.get("/portfolio/me/history")
    assert history.status_code == 200
    assert isinstance(history.json(), list)

    for symbol, quantity, side, key in [
        ("INFY", 5, "buy", "ledger-buy-5"),
        ("INFY", 3, "buy", "ledger-buy-3"),
        ("INFY", 2, "sell", "ledger-sell-2"),
        ("INFY", 6, "sell", "ledger-sell-6"),
    ]:
        response = client.post("/trading/trade", json={
            "symbol": symbol, "quantity": quantity, "trade_type": side,
            "order_type": "market", "idempotency_key": key,
        }, headers=csrf_headers)
        assert response.status_code == 200
    ledger = client.get("/trading/history?symbol=INFY")
    assert ledger.status_code == 200
    assert len(ledger.json()) == 4
    assert {row["side"] for row in ledger.json()} == {"buy", "sell"}
    assert all(row["total_value"] > 0 for row in ledger.json())
    assert all(holding["symbol"] != "INFY" for holding in client.get("/portfolio/me").json())
    assert len(client.get("/trading/history?side=buy&symbol=INFY").json()) == 2
    assert client.get(
        "/trading/history?start_date=2030-01-02&end_date=2029-01-01"
    ).status_code == 400

    idempotent_payload = {
        "symbol": "HDFCBANK", "quantity": 1, "trade_type": "buy",
        "order_type": "market", "idempotency_key": "single-order-key",
    }
    first_order = client.post("/trading/trade", json=idempotent_payload, headers=csrf_headers)
    repeated_order = client.post("/trading/trade", json=idempotent_payload, headers=csrf_headers)
    assert first_order.status_code == repeated_order.status_code == 200
    assert first_order.json()["id"] == repeated_order.json()["id"]

    market_list = client.get("/market/stocks?q=TCS&sector=Information%20Technology&page_size=1")
    assert market_list.status_code == 200
    assert market_list.json()["total"] >= 1
    assert len(market_list.json()["stocks"]) == 1

    market = client.get("/market/stocks/TCS?timeframe=1M")
    assert market.status_code == 200
    assert market.json()["market"] == "SIMULATED"
    assert market.json()["simulated"] is True
    assert "change" in market.json()
    assert "percent_change" in market.json()
    assert "previous_close" in market.json()
    assert market.json()["history"]
    yearly_market = client.get("/market/stocks/TCS?timeframe=1Y")
    assert yearly_market.status_code == 200
    assert yearly_market.json()["history_interval"] == "1D"
    assert yearly_market.json()["history_source"] == "LEGACY_SEEDED"
    assert len(yearly_market.json()["history"]) == 365

    added = client.post("/watchlist/me", json={"symbol": "TCS"}, headers=csrf_headers)
    assert added.status_code == 200
    assert len(client.get("/watchlist/me").json()) == 1

    modules = client.get("/learning/modules")
    assert modules.status_code == 200
    assert len(modules.json()) == 10
    progress = client.post(
        "/learning/progress/me/lessons/1-1/complete",
        headers=csrf_headers,
    )
    assert progress.status_code == 200
    assert progress.json()["percent_complete"] == 25.0
    assert "newly_unlocked_achievements" in progress.json()

    achievements = client.get("/achievements/me")
    assert achievements.status_code == 200
    assert achievements.json()["total"] == 100

    leaderboard = client.get("/leaderboard")
    assert leaderboard.status_code == 200
    assert sum(1 for row in leaderboard.json() if row["is_bot"]) == 99


def _register(client, unique, email=None):
    email = email or f"auth-{unique}@example.com"
    return client.post("/api/auth/register", json={
        "full_name": f"Test User {unique}",
        "email": email,
        "password": "Password123!",
        "confirm_password": "Password123!",
        "terms_accepted": True,
    })


if __name__ == "__main__":
    test_wallet_learning_market_watchlist_achievements_and_bots()
    print("Focused backend feature test passed")
