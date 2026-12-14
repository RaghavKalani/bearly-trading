# Bearly Trading market engine

The market engine is a standalone Python process that updates the existing
`market_instruments` and `market_candles` tables shared with the backend. It
simulates prices; it does not fetch live stock quotes. The web application
continues to serve the last committed prices if the engine is stopped or fails.

## Setup and start

Use the same database as the backend. From the repository root, create a
virtual environment and install the engine dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r market_engine\requirements.txt
Copy-Item market_engine\.env.example market_engine\.env
```

Set `DATABASE_URL` in `market_engine\.env` to the same database URL used by the
backend. Do not commit the `.env` file. Before starting the engine, apply the
backend migrations to that database using the backend's existing
`DATABASE_URL_UNPOOLED` setting:

```powershell
Push-Location bearly_trading_backend
python -m alembic upgrade head
Pop-Location
```

Start the engine from the repository root as a separate process (not from a
FastAPI startup hook):

```powershell
python -m market_engine.app.main
```

Set the engine's `DATABASE_URL` to the same Neon database as the backend.
Migrations use the backend's direct `DATABASE_URL_UNPOOLED`; engine queries
use `DATABASE_URL`, which may be Neon transaction-pooled. The engine uses an
atomic database-row lease rather than a PostgreSQL session advisory lock, so
lease ownership does not depend on a pooled connection retaining a session.

The scheduler logs startup, each committed cycle, failures, and shutdown. Stop
the foreground process with Ctrl+C. A second process exits at startup if the
lease is held. The lease row is locked in the same transaction as the price
writes, and ownership is validated against an independent database heartbeat.
The heartbeat runs in short transactions while a cycle is processing, so a
slow price transaction or commit does not make a live engine appear expired.
The heartbeat expires if the process stops; another engine can then reclaim
the lease. A process that cannot renew or validate its heartbeat stops without
committing prices.

The repository does not contain a provider-specific deployment manifest. A
Linux systemd example is in `deploy/bearly-market-engine.service.example`.
Install it as `/etc/systemd/system/bearly-market-engine.service`, adjust its
user, paths, and Python environment, and create the referenced environment
file with a protected `DATABASE_URL` setting (do not put credentials in the
unit file). Then use:

```sh
sudo systemctl daemon-reload
sudo systemctl enable --now bearly-market-engine
sudo systemctl status bearly-market-engine
sudo journalctl -u bearly-market-engine -f
sudo systemctl stop bearly-market-engine
```

For another hosting platform, configure the command
`python -m market_engine.app.main` as a single dedicated worker/service, pass
`DATABASE_URL` through its secret environment mechanism, and send SIGTERM for
graceful shutdown. Keep this worker separate from FastAPI and run only one
worker per shared database. The FastAPI application does not start the engine.

## Price simulation and persistence

`market_engine/settings.json` configures the five-second cycle, one-cent tick,
market/sector/stock volatility, momentum, mean reversion, sector multipliers,
event probabilities, and the optional reference-data sync.

Each cycle starts from each instrument's latest stored `current_price`. A
regime (bullish, neutral, or bearish) supplies a small drift; Gaussian market,
sector, and instrument returns, stored momentum, and mean reversion toward
`base_price` contribute to the ordinary return. This sum is clamped to
[-10%, +10%] per cycle, limiting normal-distribution tails while retaining the
configured roughly 2–3% typical absolute movement. The cap applies only to
this ordinary component, not to event shocks.

An event shock is applied as a separate multiplicative factor after the
ordinary return: `new_price = old_price * (1 + clamped_ordinary_return) *
(1 + direction * effective_event_magnitude)`. The effective magnitude is
`magnitude * sensitivity`, clamped to 15–20% for occasional events and 50–75%
for extreme events. Thus these shock ranges are preserved and are not clipped
by the ordinary-return cap. `sensitivity` is configured per event between
0.95 and 1.05; the total cycle move also includes the capped ordinary
component. An already-applied volatility-storm event instead adds a separately
bounded [-10%, +10%] random factor on subsequent cycles. Tick rounding enforces
a positive minimum price.
The engine updates existing instrument records; it does not reset prices to
their seed values. A simulated market cap is written only when a positive
shares-outstanding value is available.

The configured normal-event probability is `0.00002` per cycle and the
extreme-event probability is `0.000001` per cycle. At a five-second cadence,
these correspond to about 0.35 normal and 0.017 extreme event draws per day
before accounting for the no-overlap rule. Normal events move their target
once; a volatility-storm event can add volatility while active. Extreme
flash-crash and mega-rally events target the whole market. Event applications
and cycles are persisted, and an event already applied in a cycle cannot be
applied twice.

Prices, cycle identity, state, events, event applications, and candle writes
are committed in one database transaction. A failed cycle rolls back without
replacing the last committed prices. Cycle IDs are derived from the scheduled
five-second time slot, making retries in a slot idempotent. A cycle older than
the latest committed cycle is skipped, preventing late work from changing a
closed minute. Trade and bot transactions lock their instrument rows while
reading prices.

Five-second updates are accumulated into one-minute OHLC candles. When a
minute closes, the engine aggregates it into 5-minute, hourly, four-hour, and
`1D_SIM` candles. Existing `1D` legacy seeded candles are preserved. The
simulated daily candle uses UTC calendar-day buckets, not NSE trading sessions. After
downtime, missed cycles and candles are not replayed or fabricated; charts can
contain gaps. When the engine has not yet generated the requested interval,
the backend can fall back to existing legacy seeded daily history at its actual
daily resolution; the API identifies this with `history_source=LEGACY_SEEDED`.
It does not present that fallback as simulated intraday data. Daily portfolio
P/L uses the current day's `1D_SIM.open`, or the previous calendar
day's `1D_SIM.close` until today's candle exists. It reports no daily value if
neither simulated baseline is available and never substitutes a legacy `1D`
candle for simulated P/L.

The backend exposes engine status and active events from `/market/status` and
with market data. The frontend polls market data on its existing five-second
refresh interval. If the engine stops, the backend still serves the last
persisted prices and reports the engine as stale after two missed cycles.

## NSE reference data

The optional importer is in `app/data_sync/nse.py`; its configuration is
`reference_sync` in `settings.json`, disabled by default. It follows report
links on NSE's reports page and parses the CM UDiFF Common Bhavcopy and CM
Security Master. It only updates reference fields for instruments already in
the application and never overwrites simulated `current_price`. It does not
store or expose raw report files. Unsupported or absent market-capitalization
and shares-outstanding values remain unset.

Automated ingestion and redistribution rights have not been confirmed. Keep
the importer disabled until those rights are established. Provider, download,
or parsing errors are logged; they do not stop price simulation. Report-page
markup and downloaded file formats can change, so the importer should be
verified against current official reports before enabling it.

## Tests

From the repository root:

```powershell
python -m pytest -q market_engine\tests
Push-Location bearly_trading_backend
python -m pytest -q test_feature_backend.py
Pop-Location
npm --prefix bearly_trading_frontend run build
```

The PostgreSQL lease concurrency test is skipped unless
`MARKET_ENGINE_TEST_DATABASE_URL` points to a disposable, already-migrated
PostgreSQL database. Do not point that test variable at the production
database.
