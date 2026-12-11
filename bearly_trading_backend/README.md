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

Set environment variables in the process environment (or use an ignored local `.env` file with Uvicorn's `--env-file` option), then run:

```powershell
$env:ALLOW_GUEST_MODE="true"
uvicorn app.main:app --reload
```

Guest mode is intended for local development only; do not enable it on a public deployment.
