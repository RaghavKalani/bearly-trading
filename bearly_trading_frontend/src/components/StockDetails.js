import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Link, useParams } from 'react-router-dom';
import { ArrowDownRight, ArrowLeft, ArrowUpRight, Star } from 'lucide-react';
import {
  getApiErrorMessage,
  MARKET_POLL_INTERVAL_MS,
  market,
  portfolio,
  trading,
  wallet,
} from '../services/api';
import CoinAmount from './CoinAmount';
import { formatCoinNumber, formatCoins } from '../utils/currency';
import { formatEventName, formatMarketTimestamp } from '../utils/market';

const timeframes = ['1D', '1W', '1M', '3M', '6M', '1Y', 'ALL'];

const StockDetails = () => {
  const { symbol = '' } = useParams();
  const normalizedSymbol = decodeURIComponent(symbol).toUpperCase();
  const [timeframe, setTimeframe] = useState('1D');
  const [stock, setStock] = useState(null);
  const [watchlist, setWatchlist] = useState([]);
  const [quantity, setQuantity] = useState('');
  const [side, setSide] = useState('buy');
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [account, setAccount] = useState(null);
  const [holdings, setHoldings] = useState([]);
  const [accountRefresh, setAccountRefresh] = useState(0);
  const idempotencyKey = useRef(null);

  useEffect(() => {
    let active = true;
    let requestId = 0;
    const fetchStock = async (initial = false) => {
      const currentRequestId = ++requestId;
      if (initial) setLoading(true);
      try {
        const response = await market.getStock(normalizedSymbol, timeframe);
        if (active && currentRequestId === requestId) {
          setStock(response.data?.stock || response.data);
          setError('');
        }
      } catch (requestError) {
        if (active && currentRequestId === requestId) {
          setError(getApiErrorMessage(requestError, 'Unable to load stock details.'));
        }
      } finally {
        if (active && initial) {
          setLoading(false);
        }
      }
    };
    fetchStock(true);
    const poll = window.setInterval(
      () => fetchStock(false),
      MARKET_POLL_INTERVAL_MS,
    );
    return () => {
      active = false;
      window.clearInterval(poll);
    };
  }, [normalizedSymbol, timeframe]);

  useEffect(() => {
    let active = true;
    market
      .getWatchlist()
      .then((response) => {
        if (active) {
          const items = Array.isArray(response.data) ? response.data : response.data?.items || [];
          setWatchlist(items.map((item) => (typeof item === 'string' ? item : item.symbol)));
        }
      })
      .catch((requestError) => {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Unable to load your watchlist.'));
        }
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    let requestId = 0;
    const refreshAccount = async () => {
      const currentRequestId = ++requestId;
      const [walletResult, holdingsResult] = await Promise.allSettled([
        wallet.getWallet(),
        portfolio.getPortfolio(),
      ]);
      if (active && currentRequestId === requestId) {
        if (walletResult.status === 'fulfilled') setAccount(walletResult.value.data);
        if (holdingsResult.status === 'fulfilled') {
          setHoldings(Array.isArray(holdingsResult.value.data) ? holdingsResult.value.data : []);
        }
      }
    };
    refreshAccount();
    const poll = window.setInterval(refreshAccount, MARKET_POLL_INTERVAL_MS);
    return () => {
      active = false;
      window.clearInterval(poll);
    };
  }, [accountRefresh]);

  const history = useMemo(() => {
    const records = stock?.history || stock?.candles || stock?.prices || [];
    return records.map((record) => ({
      ...record,
      time: record.timestamp || record.datetime || record.date || record.time,
      open: Number(record.open),
      high: Number(record.high),
      low: Number(record.low),
      close: Number(record.close),
      volume: Number(record.volume || 0),
    }));
  }, [stock]);
  const latest = history[history.length - 1] || {};
  const price = Number(stock?.price ?? stock?.current_price ?? latest.close ?? 0);
  const change = Number(stock?.change ?? stock?.price_change ?? 0);
  const changePercent = Number(
    stock?.percent_change ?? stock?.change_percent ?? stock?.change_pct ?? 0,
  );
  const isPositive = change >= 0;
  const isWatched = watchlist.includes(normalizedSymbol);

  const toggleWatchlist = async () => {
    setError('');
    try {
      if (isWatched) {
        await market.removeFromWatchlist(normalizedSymbol);
        setWatchlist((current) => current.filter((item) => item !== normalizedSymbol));
      } else {
        await market.addToWatchlist(normalizedSymbol);
        setWatchlist((current) => [...current, normalizedSymbol]);
      }
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Unable to update your watchlist.'));
    }
  };

  const submitTrade = async (event) => {
    event.preventDefault();
    setError('');
    setSuccess('');
    const shareCount = Number(quantity);
    if (!Number.isInteger(shareCount) || shareCount <= 0) {
      setError('Enter a positive whole-number quantity.');
      return;
    }
    setSubmitting(true);
    try {
      idempotencyKey.current ||= window.crypto.randomUUID();
      await trading.executeTrade({
        symbol: normalizedSymbol,
        quantity: shareCount,
        trade_type: side,
        order_type: 'market',
        idempotency_key: idempotencyKey.current,
      });
      setSuccess(`${side === 'buy' ? 'Buy' : 'Sell'} order placed for ${shareCount} ${normalizedSymbol} share${shareCount === 1 ? '' : 's'}.`);
      setQuantity('');
      idempotencyKey.current = null;
      setAccountRefresh((current) => current + 1);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Unable to place this order.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <Link to="/market" className="inline-flex items-center gap-2 text-sm text-muted transition hover:text-gold-light">
        <ArrowLeft size={16} />
        Back to market
      </Link>

      {error && (
        <div role="alert" className="rounded-lg border border-negative/40 bg-negative/10 px-4 py-3 text-sm text-ink">
          {error}
        </div>
      )}
      {success && (
        <div role="status" className="rounded-lg border border-positive/40 bg-positive/10 px-4 py-3 text-sm text-ink">
          {success}
        </div>
      )}

      <section className="flex flex-col justify-between gap-5 rounded-xl border border-line bg-panel p-5 shadow-panel sm:flex-row sm:items-center sm:p-6">
        <div>
          <div className="flex items-center gap-3">
            <h2 className="text-2xl font-semibold tracking-tight">{stock?.name || stock?.company_name || normalizedSymbol}</h2>
            <span className="rounded-md border border-line bg-midnight px-2 py-1 text-xs font-medium text-muted">
              {normalizedSymbol}
            </span>
          </div>
          <p className="mt-2 text-sm text-muted">
            {stock?.sector || stock?.exchange || 'Stock details'}
            {(stock?.simulated || stock?.is_simulated || stock?.market === 'SIMULATED') &&
              ' · SIMULATED MARKET · 24/7'}
          </p>
          <p className="mt-1 text-xs text-muted">
            Regime: {stock?.regime || 'neutral'} · Updated: {formatMarketTimestamp(stock?.last_updated_at)}
          </p>
          {stock?.active_events?.length > 0 && (
            <p className="mt-1 text-xs text-gold-light">
              Events: {stock.active_events.map((event) => formatEventName(event.event_type)).join(', ')}
            </p>
          )}
        </div>
        <div className="flex items-end gap-3">
          <p className="text-3xl font-semibold tracking-tight text-gold-light">
            {loading ? 'Loading…' : formatCoins(price)}
          </p>
          <p className={`mb-1 inline-flex items-center gap-1 text-sm ${isPositive ? 'text-positive' : 'text-negative'}`}>
            {isPositive ? <ArrowUpRight size={15} /> : <ArrowDownRight size={15} />}
            {formatCoins(Math.abs(change))} ({changePercent.toFixed(2)}%)
          </p>
        </div>
      </section>

      <section className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="rounded-xl border border-line bg-panel p-5 shadow-panel xl:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="font-semibold">Price history</h3>
              <p className="mt-1 text-sm text-muted">OHLC price and volume from the selected timeframe.</p>
            </div>
            <div className="flex flex-wrap gap-1 rounded-lg border border-line bg-midnight p-1" role="group" aria-label="Chart timeframe">
              {timeframes.map((period) => (
                <button
                  type="button"
                  key={period}
                  onClick={() => setTimeframe(period)}
                  aria-pressed={timeframe === period}
                  className={`rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors ${
                    timeframe === period ? 'bg-gold/15 text-gold-light' : 'text-muted hover:text-ink'
                  }`}
                >
                  {period}
                </button>
              ))}
            </div>
          </div>
          {loading ? (
            <div className="flex h-72 items-center justify-center text-sm text-muted">Loading chart…</div>
          ) : history.length ? (
            <div className="mt-5 h-72 min-w-0">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={history} margin={{ top: 8, right: 12, bottom: 4, left: 4 }}>
                  <CartesianGrid stroke="#31435A" strokeDasharray="3 5" vertical={false} />
                  <XAxis
                    dataKey="time"
                    tick={{ fill: '#AAB6C8', fontSize: 11 }}
                    axisLine={{ stroke: '#31435A' }}
                    tickLine={false}
                    minTickGap={24}
                  />
                  <YAxis
                    yAxisId="price"
                    orientation="left"
                    tick={{ fill: '#AAB6C8', fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                    domain={['auto', 'auto']}
                    tickFormatter={formatCoinNumber}
                  />
                  <YAxis yAxisId="volume" orientation="right" hide />
                  <Tooltip
                    formatter={(value, name) =>
                      name === 'Volume'
                        ? [Number(value).toLocaleString('en-IN'), name]
                        : [formatCoins(Number(value)), name]
                    }
                    contentStyle={{
                      backgroundColor: '#182943',
                      border: '1px solid #31435A',
                      borderRadius: '8px',
                      color: '#F5F5F5',
                    }}
                  />
                  <Bar yAxisId="volume" dataKey="volume" name="Volume" fill="#71839D" opacity={0.24} />
                  <Line
                    yAxisId="price"
                    type="monotone"
                    dataKey="close"
                    name="Close"
                    stroke="#C9A451"
                    strokeWidth={2}
                    dot={false}
                    activeDot={{ r: 4, fill: '#E0BD70', stroke: '#101C32' }}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-72 items-center justify-center px-6 text-center text-sm text-muted">
              Historical prices are not available for this symbol and timeframe.
            </div>
          )}
          <div className="mt-4 grid grid-cols-2 gap-3 border-t border-line pt-4 sm:grid-cols-4">
            <OhlcValue label="Open" value={stock?.open ?? latest.open} />
            <OhlcValue label="High" value={stock?.high ?? latest.high} />
            <OhlcValue label="Low" value={stock?.low ?? latest.low} />
            <OhlcValue label="Volume" value={stock?.volume ?? latest.volume} volume />
          </div>
        </div>

        <div className="space-y-4">
          <div className="rounded-xl border border-line bg-panel p-5 shadow-panel">
            <div className="flex items-center justify-between">
              <h3 className="font-semibold">Trade {normalizedSymbol}</h3>
              <button
                type="button"
                onClick={toggleWatchlist}
                aria-label={`${isWatched ? 'Remove from' : 'Add to'} watchlist`}
                className={`rounded-lg border border-line p-2 transition-colors ${
                  isWatched ? 'text-gold' : 'text-muted hover:text-gold-light'
                }`}
              >
                <Star size={17} fill={isWatched ? 'currentColor' : 'none'} />
              </button>
            </div>
            <form onSubmit={submitTrade} className="mt-5 space-y-4">
              <div className="grid grid-cols-2 gap-2">
                {['buy', 'sell'].map((tradeSide) => (
                  <button
                    type="button"
                    key={tradeSide}
                      onClick={() => {
                        idempotencyKey.current = null;
                        setSide(tradeSide);
                      }}
                    aria-pressed={side === tradeSide}
                    className={`rounded-lg border px-3 py-2 text-sm font-medium capitalize transition-colors ${
                      side === tradeSide
                        ? tradeSide === 'buy'
                          ? 'border-positive/60 bg-positive/10 text-positive'
                          : 'border-negative/60 bg-negative/10 text-negative'
                        : 'border-line bg-midnight text-muted'
                    }`}
                  >
                    {tradeSide}
                  </button>
                ))}
              </div>
              <div>
                <label htmlFor="detail-quantity" className="mb-2 block text-sm font-medium text-muted">
                  Quantity
                </label>
                <input
                  id="detail-quantity"
                  type="number"
                  min="1"
                  step="1"
                  value={quantity}
                  onChange={(event) => {
                    idempotencyKey.current = null;
                    setQuantity(event.target.value);
                  }}
                  placeholder="Shares"
                  className="w-full rounded-lg border-line bg-midnight px-3 py-2.5 text-ink placeholder:text-muted/70 focus:border-gold focus:ring-gold"
                  required
                />
              </div>
              <div className="rounded-lg border border-line bg-midnight p-3">
                <p className="text-xs text-muted">Available virtual cash</p>
                <p className="mt-1 font-medium">
                  {account ? <CoinAmount value={account.available_cash} /> : 'Loading account…'}
                </p>
                <p className="mt-3 text-xs text-muted">
                  Current holding: {holdings.find((holding) => holding.symbol === normalizedSymbol)?.quantity || 0} shares
                </p>
                <p className="mt-3 text-xs text-muted">Indicative order value</p>
                <p className="mt-1 font-semibold text-ink">
                  {quantity && Number.isFinite(price) ? <CoinAmount value={price * Number(quantity)} /> : '—'}
                </p>
              </div>
              <button
                type="submit"
                disabled={submitting || loading}
                className={`w-full rounded-lg px-4 py-2.5 text-sm font-semibold text-navy transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
                  side === 'buy' ? 'bg-gold hover:bg-gold-light' : 'bg-ink hover:bg-white'
                }`}
              >
                {submitting ? 'Submitting…' : `${side === 'buy' ? 'Buy' : 'Sell'} ${normalizedSymbol}`}
              </button>
              <p className="text-xs leading-5 text-muted">
                Market order · final execution uses the server's current simulator price.
              </p>
            </form>
          </div>
          <div className="rounded-xl border border-line bg-midnight p-4 text-sm">
            <p className="font-medium">Company information</p>
            <p className="mt-2 text-muted">
              {stock?.description || stock?.company_info || 'No additional company information is available.'}
            </p>
          </div>
        </div>
      </section>
    </div>
  );
};

const OhlcValue = ({ label, value, volume = false }) => (
  <div>
    <p className="text-xs text-muted">{label}</p>
    <p className="mt-1 text-sm font-medium text-ink">
      {value === undefined || value === null
        ? '—'
        : volume
          ? Number(value).toLocaleString('en-IN')
          : formatCoins(Number(value))}
    </p>
  </div>
);

export default StockDetails;
