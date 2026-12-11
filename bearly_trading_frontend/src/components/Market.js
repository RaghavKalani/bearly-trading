import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowDownRight, ArrowUpRight, Search, Star } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { getApiErrorMessage, market } from '../services/api';

const formatCurrency = (value) =>
  new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format(value);

const Market = () => {
  const { user } = useAuth();
  const userId = user?.id ?? user?.user_id;
  const [stocks, setStocks] = useState([]);
  const [watchlist, setWatchlist] = useState([]);
  const [query, setQuery] = useState('');
  const [showWatchlist, setShowWatchlist] = useState(false);
  const [sectors, setSectors] = useState([]);
  const [indices, setIndices] = useState([]);
  const [sector, setSector] = useState('');
  const [selectedIndex, setSelectedIndex] = useState('');
  const [sortBy, setSortBy] = useState('symbol');
  const [sortOrder, setSortOrder] = useState('asc');
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [topGainers, setTopGainers] = useState([]);
  const [topLosers, setTopLosers] = useState([]);
  const [mostActive, setMostActive] = useState([]);
  const [marketStatus, setMarketStatus] = useState('Unavailable');
  const [isSimulated, setIsSimulated] = useState(false);
  const [loading, setLoading] = useState(true);
  const [updatingSymbol, setUpdatingSymbol] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    const fetchWatchlist = async () => {
      if (!userId) {
        setError('Your account could not be identified. Please sign in again.');
        setLoading(false);
        return;
      }
      try {
        const watchlistResponse = await market.getWatchlist(userId);
        if (!active) return;
        const watchlistData = Array.isArray(watchlistResponse.data)
          ? watchlistResponse.data
          : watchlistResponse.data?.items || [];
        setWatchlist(watchlistData.map((item) => (typeof item === 'string' ? item : item.symbol)));
        setError('');
      } catch (requestError) {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Unable to load your watchlist.'));
        }
      }
    };
    fetchWatchlist();
    return () => {
      active = false;
    };
  }, [userId]);

  useEffect(() => {
    let active = true;
    const fetchMarket = async () => {
      if (showWatchlist && watchlist.length === 0) {
        setStocks([]);
        setTotal(0);
        setLoading(false);
        return;
      }
      setLoading(true);
      try {
        const response = await market.getStocks({
          q: query.trim(),
          sector,
          index: selectedIndex,
          sort_by: sortBy,
          order: sortOrder,
          page,
          page_size: 50,
          ...(showWatchlist ? { symbols: watchlist.join(',') } : {}),
        });
        if (!active) return;
        const payload = response.data;
        setStocks(payload?.stocks || []);
        setTotal(payload?.total || 0);
        setSectors(payload?.sectors || []);
        setIndices(payload?.indices || []);
        setTopGainers(payload?.top_gainers || []);
        setTopLosers(payload?.top_losers || []);
        setMostActive(payload?.most_active || []);
        setMarketStatus(
          payload?.market_status || payload?.status || 'Unavailable',
        );
        setIsSimulated(
          Boolean(
            payload?.is_simulated ??
              payload?.simulated ??
              (String(payload?.market || '').toUpperCase() === 'SIMULATED' ||
                String(payload?.market_status || '').toUpperCase().includes('SIMULATED')),
          ),
        );
        setError('');
      } catch (requestError) {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Unable to load market data.'));
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    fetchMarket();
    return () => {
      active = false;
    };
  }, [query, sector, selectedIndex, sortBy, sortOrder, page, showWatchlist, watchlist]);

  const toggleWatchlist = async (symbol) => {
    if (!userId) return;
    setUpdatingSymbol(symbol);
    setError('');
    try {
      if (watchlist.includes(symbol)) {
        await market.removeFromWatchlist(userId, symbol);
        setWatchlist((current) => current.filter((item) => item !== symbol));
      } else {
        await market.addToWatchlist(userId, symbol);
        setWatchlist((current) => [...current, symbol]);
      }
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, `Unable to update ${symbol} in your watchlist.`));
    } finally {
      setUpdatingSymbol('');
    }
  };

  return (
    <div className="space-y-6">
      <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-sm font-medium text-gold">Market workspace</p>
          <h2 className="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">Market</h2>
          <p className="mt-2 text-sm text-muted">
            Browse available symbols, follow prices, and open detailed charts.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-2 rounded-full border border-line bg-midnight px-3 py-1.5 text-xs text-muted">
            <span className="h-1.5 w-1.5 rounded-full bg-gold" />
            {marketStatus}
          </span>
          {isSimulated && (
            <span className="rounded-full border border-gold/30 bg-gold/10 px-3 py-1.5 text-xs text-gold-light">
              Simulated prices
            </span>
          )}
        </div>
      </section>

      {error && (
        <div role="alert" className="rounded-lg border border-negative/40 bg-negative/10 px-4 py-3 text-sm text-ink">
          {error}
        </div>
      )}

      {!loading && stocks.length > 0 && (
        <section className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <MarketMovers title="Top gainers" stocks={topGainers} positive />
          <MarketMovers title="Top decliners" stocks={topLosers} />
          <MarketMovers title="Most active" stocks={mostActive} active />
        </section>
      )}

      <section className="overflow-hidden rounded-xl border border-line bg-panel shadow-panel">
        <div className="flex flex-col gap-3 border-b border-line p-4 sm:flex-row sm:items-center sm:justify-between sm:px-5">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => { setShowWatchlist(false); setPage(1); }}
              className={`rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                !showWatchlist ? 'bg-gold/10 text-gold-light' : 'text-muted hover:bg-midnight hover:text-ink'
              }`}
            >
              All stocks
            </button>
            <button
              type="button"
              onClick={() => { setShowWatchlist(true); setPage(1); }}
              className={`rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                showWatchlist ? 'bg-gold/10 text-gold-light' : 'text-muted hover:bg-midnight hover:text-ink'
              }`}
            >
              Watchlist ({watchlist.length})
            </button>
          </div>
          <label className="relative block w-full sm:max-w-xs">
            <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
            <input
              type="search"
              value={query}
              onChange={(event) => { setQuery(event.target.value); setPage(1); }}
              placeholder="Search symbol or company"
              className="w-full rounded-lg border-line bg-midnight py-2 pl-9 pr-3 text-sm text-ink placeholder:text-muted/70 focus:border-gold focus:ring-gold"
            />
          </label>
          <select
            value={sector}
            onChange={(event) => { setSector(event.target.value); setPage(1); }}
            aria-label="Filter by sector"
            className="rounded-lg border-line bg-midnight px-3 py-2 text-sm text-ink focus:border-gold focus:ring-gold"
          >
            <option value="">All sectors</option>
            {sectors.map((item) => <option key={item} value={item}>{item}</option>)}
          </select>
          <select
            value={selectedIndex}
            onChange={(event) => { setSelectedIndex(event.target.value); setPage(1); }}
            aria-label="Filter by index"
            className="rounded-lg border-line bg-midnight px-3 py-2 text-sm text-ink focus:border-gold focus:ring-gold"
          >
            <option value="">All indices</option>
            {indices.map((item) => <option key={item} value={item}>{item}</option>)}
          </select>
          <select
            value={`${sortBy}:${sortOrder}`}
            onChange={(event) => {
              const [nextSortBy, nextSortOrder] = event.target.value.split(':');
              setSortBy(nextSortBy);
              setSortOrder(nextSortOrder);
              setPage(1);
            }}
            aria-label="Sort stocks"
            className="rounded-lg border-line bg-midnight px-3 py-2 text-sm text-ink focus:border-gold focus:ring-gold"
          >
            <option value="symbol:asc">Symbol A–Z</option>
            <option value="price:desc">Price: high to low</option>
            <option value="price:asc">Price: low to high</option>
            <option value="change:desc">Change: highest first</option>
            <option value="change:asc">Change: lowest first</option>
            <option value="volume:desc">Volume: highest first</option>
          </select>
        </div>

        {loading ? (
          <div className="p-10 text-center text-sm text-muted">Loading market data…</div>
        ) : stocks.length ? (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead className="bg-midnight text-xs uppercase tracking-wide text-muted">
                <tr>
                  <th className="px-5 py-3 font-medium">Symbol</th>
                  <th className="px-5 py-3 font-medium">Company</th>
                  <th className="px-5 py-3 text-right font-medium">Price</th>
                  <th className="px-5 py-3 text-right font-medium">Change</th>
                  <th className="px-5 py-3 text-right font-medium">Volume</th>
                  <th className="px-5 py-3 text-right font-medium">Watchlist</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {stocks.map((stock) => {
                  const change = Number(stock.change ?? stock.price_change ?? 0);
                  const percentageChange = changePercent(stock);
                  const isPositive = change >= 0;
                  return (
                    <tr key={stock.symbol} className="transition-colors hover:bg-midnight/60">
                      <td className="px-5 py-4">
                        <Link to={`/market/${encodeURIComponent(stock.symbol)}`} className="font-semibold text-gold-light hover:text-gold">
                          {stock.symbol}
                        </Link>
                      </td>
                      <td className="px-5 py-4 text-muted">{stock.name || stock.company_name || '—'}</td>
                      <td className="px-5 py-4 text-right font-medium">
                        {formatCurrency(Number(stock.price ?? stock.current_price ?? 0))}
                      </td>
                      <td className={`px-5 py-4 text-right ${isPositive ? 'text-positive' : 'text-negative'}`}>
                        <span className="inline-flex items-center justify-end gap-1">
                          {isPositive ? <ArrowUpRight size={14} /> : <ArrowDownRight size={14} />}
                          {formatCurrency(Math.abs(change))} ({percentageChange.toFixed(2)}%)
                        </span>
                      </td>
                      <td className="px-5 py-4 text-right text-muted">
                        {stock.volume === undefined ? '—' : Number(stock.volume).toLocaleString('en-IN')}
                      </td>
                      <td className="px-5 py-4 text-right">
                        <button
                          type="button"
                          onClick={() => toggleWatchlist(stock.symbol)}
                          disabled={updatingSymbol === stock.symbol}
                          aria-label={`${watchlist.includes(stock.symbol) ? 'Remove' : 'Add'} ${stock.symbol} ${watchlist.includes(stock.symbol) ? 'from' : 'to'} watchlist`}
                          className={`rounded-md p-2 transition-colors disabled:opacity-50 ${
                            watchlist.includes(stock.symbol) ? 'text-gold' : 'text-muted hover:text-gold-light'
                          }`}
                        >
                          <Star size={17} fill={watchlist.includes(stock.symbol) ? 'currentColor' : 'none'} />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="p-10 text-center text-sm text-muted">
            {showWatchlist ? 'Your watchlist is empty.' : 'No stocks match your search.'}
          </div>
        )}
        {!loading && total > 0 && (
          <div className="flex items-center justify-between border-t border-line px-4 py-3 text-sm text-muted">
            <span>{(page - 1) * 50 + 1}–{Math.min(page * 50, total)} of {total}</span>
            <div className="flex gap-2">
              <button type="button" disabled={page <= 1} onClick={() => setPage((value) => value - 1)}
                className="rounded-md border border-line px-3 py-1.5 disabled:opacity-40">Previous</button>
              <button type="button" disabled={page * 50 >= total} onClick={() => setPage((value) => value + 1)}
                className="rounded-md border border-line px-3 py-1.5 disabled:opacity-40">Next</button>
            </div>
          </div>
        )}
      </section>
    </div>
  );
};

const MarketMovers = ({ title, stocks, positive = false, active = false }) => (
  <div className="rounded-xl border border-line bg-panel p-4 shadow-panel">
    <h3 className="text-sm font-semibold">{title}</h3>
    {stocks.length ? (
      <ul className="mt-3 divide-y divide-line">
        {stocks.map((stock) => (
          <li key={stock.symbol} className="flex items-center justify-between gap-3 py-2.5 text-sm">
            <span className="truncate font-medium">{stock.symbol}</span>
            <span className={`shrink-0 ${active ? 'text-muted' : positive ? 'text-positive' : 'text-negative'}`}>
              {active ? Number(stock.volume || 0).toLocaleString('en-IN') : `${changePercent(stock).toFixed(2)}%`}
            </span>
          </li>
        ))}
      </ul>
    ) : (
      <p className="mt-3 text-sm text-muted">No market data available.</p>
    )}
  </div>
);

const changePercent = (stock) =>
  Number(stock.percent_change ?? stock.change_percent ?? stock.change_pct ?? 0);

export default Market;
