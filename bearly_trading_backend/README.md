# Bearly Trading backend

## NSE stock universe

From this directory, synchronize the current NIFTY 50 and NIFTY 500 constituents:

```powershell
python -m app.sync_nse_universe
```

The importer reads the official constituent CSVs from [NIFTY Indices](https://www.niftyindices.com/), validates both files before updating the database, and keeps NIFTY 50/NIFTY 500 membership for search and filtering. It can be rerun safely as the indices change. Shares outside the current imported universe are retained in the database but are not eligible for simulated trading.

All displayed prices and historical OHLC candles are deterministic simulated values, not live NSE prices. The interface and API label them as simulated.

## Razorpay wallet payments

Direct wallet-credit endpoints are disabled. Credits are added only after the backend verifies the checkout signature and confirms a captured payment with Razorpay, or receives a valid captured-payment webhook. Use Razorpay test credentials for development:

```text
RAZORPAY_MODE=test
RAZORPAY_KEY_ID=rzp_test_...
RAZORPAY_KEY_SECRET=...
RAZORPAY_WEBHOOK_SECRET=...
```

Live mode additionally requires `RAZORPAY_MODE=live`, matching `rzp_live_...` credentials, and `RAZORPAY_LIVE_APPROVED=true`. Keep live payments disabled until Razorpay has confirmed that this virtual-credit use case is permitted for the merchant account. Never commit credentials to the repository.

## Run locally

Install the backend dependencies from this directory:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

Set `DATABASE_URL` to the pooled Neon connection string for application queries and `DATABASE_URL_UNPOOLED` to the direct connection string for Alembic migrations. Both values are required; the backend does not silently fall back to SQLite. Never paste either value into source code or commit `.env`. Apply schema changes using the direct connection:

```powershell
.\venv\Scripts\alembic.exe upgrade head
```

Set `APP_ENV=production`, `SESSION_COOKIE_SECURE=true`, and `SESSION_COOKIE_SAMESITE=none` when the browser frontend and API are on different sites. `FRONTEND_ORIGINS` is a comma-separated allowlist of exact browser origins.

The existing local SQLite database is retained as a separate backup/source and is not modified by Neon migrations. SQLite is used only when a SQLite URL is explicitly configured, such as by the isolated backend tests. PostgreSQL startup requires the current Alembic revision; run migrations before starting the API.

Start the API from this directory:

```powershell
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Authentication uses Argon2id password hashes and server-side sessions. The browser receives a Secure/HTTP-only session cookie and a CSRF token held only in memory. Regular sessions expire after 12 hours; “Remember me” sessions expire after 30 days. Changing a password or signing out all devices revokes every active session.

New registrations receive 100,000 virtual Coins in the same transaction as the account, profile, wallet, and initial ledger entry. Coins are in-app simulation units, not legal tender, deposits, investments, or withdrawable cash. Email verification and email-based password recovery are unavailable until an email provider is configured.

Existing users retain their integer database primary keys and receive additive UUID public IDs. Existing SQLite records can be transferred while preserving those keys and their relationships; keep a verified SQLite backup before any transfer.
