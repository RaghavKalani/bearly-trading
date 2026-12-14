import React, { useEffect, useMemo, useState } from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  ArrowDownRight,
  ArrowUpRight,
  Award,
  Briefcase,
  Clock3,
  Wallet as WalletIcon,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import CoinAmount from './CoinAmount';
import { formatCoinNumber, formatCoins } from '../utils/currency';
import {
  achievements,
  getApiErrorMessage,
  market,
  MARKET_POLL_INTERVAL_MS,
  portfolio,
  trading,
  wallet,
} from '../services/api';

const chartColors = ['#C9A451', '#E0BD70', '#71839D', '#65B88A', '#8CA1BC'];

const Dashboard = () => {
  const { user } = useAuth();
  const displayName = user?.display_name || user?.full_name || 'Trader';
  const [holdings, setHoldings] = useState([]);
  const [trades, setTrades] = useState([]);
  const [walletData, setWalletData] = useState(null);
  const [stocks, setStocks] = useState([]);
  const [marketStatus, setMarketStatus] = useState('Market data unavailable');
  const [watchlist, setWatchlist] = useState([]);
  const [history, setHistory] = useState([]);
  const [achievementData, setAchievementData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [errors, setErrors] = useState({});

  useEffect(() => {
    let active = true;

    const loadDashboard = async () => {
      const results = await Promise.allSettled([
        portfolio.getPortfolio(),
        trading.getTradeHistory(),
        wallet.getWallet(),
        market.getStocks(),
        market.getWatchlist(),
        portfolio.getHistory(),
        achievements.getAchievements(),
      ]);

      if (!active) return;
      const nextErrors = {};
      const [portfolioResult, tradesResult, walletResult, marketResult, watchlistResult, historyResult, achievementsResult] = results;

      if (portfolioResult.status === 'fulfilled') {
        const data = portfolioResult.value.data;
        setHoldings(Array.isArray(data) ? data : data?.holdings || []);
      } else {
        nextErrors.portfolio = getApiErrorMessage(portfolioResult.reason, 'Unable to load holdings.');
      }

      if (tradesResult.status === 'fulfilled') {
        const data = tradesResult.value.data;
        setTrades(Array.isArray(data) ? data : data?.trades || []);
      } else {
        nextErrors.trades = getApiErrorMessage(tradesResult.reason, 'Unable to load trade history.');
      }

      if (walletResult.status === 'fulfilled') {
        setWalletData(walletResult.value.data);
      } else {
        nextErrors.wallet = getApiErrorMessage(walletResult.reason, 'Unable to load wallet details.');
      }

      if (marketResult.status === 'fulfilled') {
        const data = marketResult.value.data;
        setStocks(Array.isArray(data) ? data : data?.stocks || []);
        setMarketStatus(data?.market_status || data?.label || data?.status || 'Paper trading');
      } else {
        nextErrors.market = getApiErrorMessage(marketResult.reason, 'Unable to load market data.');
      }

      if (watchlistResult.status === 'fulfilled') {
        const data = watchlistResult.value.data;
        const items = Array.isArray(data) ? data : data?.items || [];
        setWatchlist(items.map((item) => (typeof item === 'string' ? item : item.symbol)));
      } else {
        nextErrors.watchlist = getApiErrorMessage(watchlistResult.reason, 'Unable to load your watchlist.');
      }

      if (historyResult.status === 'fulfilled') {
        const data = historyResult.value.data;
        setHistory(Array.isArray(data) ? data : data?.snapshots || data?.history || []);
      } else {
        nextErrors.history = getApiErrorMessage(historyResult.reason, 'Unable to load portfolio history.');
      }

      if (achievementsResult.status === 'fulfilled') {
        setAchievementData(achievementsResult.value.data);
      } else {
        nextErrors.achievements = getApiErrorMessage(achievementsResult.reason, 'Unable to load achievements.');
      }

      setErrors(nextErrors);
      setLoading(false);
    };

    loadDashboard();
    return () => {
      active = false;
    };
  }, [user?.id]);

  useEffect(() => {
    let active = true;
    let requestId = 0;
    const refreshLiveMarket = async () => {
      const currentRequestId = ++requestId;
      const results = await Promise.allSettled([
        portfolio.getPortfolio(),
        wallet.getWallet(),
        market.getStocks(),
      ]);
      if (!active || currentRequestId !== requestId) return;

      const [portfolioResult, walletResult, marketResult] = results;
      if (portfolioResult.status === 'fulfilled') {
        const data = portfolioResult.value.data;
        setHoldings(Array.isArray(data) ? data : data?.holdings || []);
      }
      if (walletResult.status === 'fulfilled') setWalletData(walletResult.value.data);
      if (marketResult.status === 'fulfilled') {
        const data = marketResult.value.data;
        setStocks(Array.isArray(data) ? data : data?.stocks || []);
        setMarketStatus(data?.market_status || data?.label || data?.status || 'Paper trading');
      }
      setErrors((current) => {
        const next = { ...current };
        [
          ['portfolio', portfolioResult],
          ['wallet', walletResult],
          ['market', marketResult],
        ].forEach(([key, result]) => {
          if (result.status === 'fulfilled') delete next[key];
          else next[key] = getApiErrorMessage(result.reason, `Unable to refresh ${key}.`);
        });
        return next;
      });
    };

    const poll = window.setInterval(refreshLiveMarket, MARKET_POLL_INTERVAL_MS);
    return () => {
      active = false;
      window.clearInterval(poll);
    };
  }, [user?.id]);

  const holdingsValue = holdings.reduce(
    (total, holding) => total + Number(holding.total_value || 0),
    0,
  );
  const cashBalance = readAmount(walletData, 'available_cash', 'balance', 'available_balance');
  const portfolioValue =
    readAmount(walletData, 'portfolio_value', 'total_portfolio_value') ??
    (cashBalance === null ? null : cashBalance + holdingsValue);
  const totalProfitLoss = readAmount(walletData, 'total_profit_loss', 'total_pnl');
  const dailyProfitLoss = readAmount(walletData, 'daily_profit_loss', 'daily_pnl');
  const allocation = useMemo(
    () =>
      holdings
        .map((holding) => ({
          name: holding.symbol,
          value: Number(holding.total_value || 0),
        }))
        .filter((holding) => holding.value > 0),
    [holdings],
  );
  const performance = useMemo(
    () =>
      history
        .map((entry) => ({
          time: entry.timestamp || entry.date || entry.recorded_at,
          value: Number(entry.portfolio_value ?? entry.value),
        }))
        .filter((entry) => entry.time && Number.isFinite(entry.value)),
    [history],
  );
  const recentTrades = trades.slice(0, 5);
  const gainers = [...stocks]
    .sort((a, b) => marketChange(b) - marketChange(a))
    .slice(0, 4);
  const recentUnlocks = getAchievementList(achievementData)
    .filter((item) => item.unlocked || item.unlocked_at)
    .slice(0, 3);
  const unlockedCount = achievementData?.unlocked ?? achievementData?.unlocked_count ?? recentUnlocks.length;
  const totalAchievements = achievementData?.total ?? achievementData?.total_count ?? 100;

  return (
    <div className="space-y-6">
      <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-sm font-medium text-gold">Your trading workspace</p>
          <h2 className="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">
            Welcome back, {displayName}
          </h2>
          <p className="mt-2 text-sm text-muted">
            A live view of your virtual wallet, portfolio, and market activity.
          </p>
        </div>
        <div className="inline-flex w-fit items-center gap-2 rounded-full border border-line bg-midnight px-3 py-1.5 text-xs text-muted">
          <span className="h-1.5 w-1.5 rounded-full bg-gold" />
          {marketStatus}
        </div>
      </section>

      {(errors.account || errors.portfolio || errors.wallet) && (
        <div role="alert" className="rounded-lg border border-negative/40 bg-negative/10 px-4 py-3 text-sm text-ink">
          {errors.account || [errors.portfolio, errors.wallet].filter(Boolean).join(' ')}
        </div>
      )}

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 2xl:grid-cols-5">
        <MetricCard
          label="Portfolio value"
          value={loading ? 'Loading…' : portfolioValue === null ? 'Unavailable' : <CoinAmount value={portfolioValue} />}
          detail="Available cash plus current holdings"
          icon={Briefcase}
          accent
        />
        <MetricCard
          label="Available virtual cash"
          value={loading ? 'Loading…' : cashBalance === null ? 'Unavailable' : <CoinAmount value={cashBalance} />}
          detail="Virtual in-app simulation units"
          icon={WalletIcon}
        />
        <MetricCard
          label="Total profit / loss"
          value={loading ? 'Loading…' : totalProfitLoss === null ? 'Unavailable' : <CoinAmount value={totalProfitLoss} />}
          detail="Calculated by the wallet service"
          icon={totalProfitLoss !== null && totalProfitLoss < 0 ? ArrowDownRight : ArrowUpRight}
          positive={totalProfitLoss !== null && totalProfitLoss >= 0}
        />
        <MetricCard
          label="Daily profit / loss"
          value={loading ? 'Loading…' : dailyProfitLoss === null ? 'Unavailable' : <CoinAmount value={dailyProfitLoss} />}
          detail="Current trading day"
          icon={dailyProfitLoss !== null && dailyProfitLoss < 0 ? ArrowDownRight : ArrowUpRight}
          positive={dailyProfitLoss !== null && dailyProfitLoss >= 0}
        />
        <MetricCard
          label="Open positions"
          value={loading ? '—' : errors.portfolio ? 'Unavailable' : holdings.length}
          detail="Assets currently held"
          icon={Briefcase}
        />
      </section>

      <section className="grid grid-cols-1 gap-6 xl:grid-cols-5">
        <div className="rounded-xl border border-line bg-panel p-5 shadow-panel xl:col-span-3">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h3 className="font-semibold">Portfolio performance</h3>
              <p className="mt-1 text-sm text-muted">Persisted portfolio snapshots from your account.</p>
            </div>
            <Link to="/portfolio" className="text-xs font-medium text-gold-light hover:text-gold">
              View portfolio
            </Link>
          </div>
          {loading ? (
            <div className="flex h-64 items-center justify-center text-sm text-muted">Loading history…</div>
          ) : performance.length > 1 ? (
            <div className="mt-4 h-64 min-w-0">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={performance} margin={{ top: 8, right: 12, bottom: 4, left: 4 }}>
                  <defs>
                    <linearGradient id="portfolio-fill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#C9A451" stopOpacity={0.28} />
                      <stop offset="95%" stopColor="#C9A451" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="#31435A" strokeDasharray="3 5" vertical={false} />
                  <XAxis
                    dataKey="time"
                    tick={{ fill: '#AAB6C8', fontSize: 11 }}
                    axisLine={{ stroke: '#31435A' }}
                    tickLine={false}
                    tickFormatter={(value) => new Date(value).toLocaleDateString('en-IN', { month: 'short', day: 'numeric' })}
                    minTickGap={28}
                  />
                  <YAxis
                    tick={{ fill: '#AAB6C8', fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                    tickFormatter={formatCoinNumber}
                  />
                  <Tooltip
                    formatter={(value) => formatCoins(Number(value))}
                    labelFormatter={(value) => new Date(value).toLocaleString('en-IN')}
                    contentStyle={{
                      backgroundColor: '#182943',
                      border: '1px solid #31435A',
                      borderRadius: '8px',
                      color: '#F5F5F5',
                    }}
                  />
                  <Area type="monotone" dataKey="value" stroke="#C9A451" strokeWidth={2} fill="url(#portfolio-fill)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <EmptyState message={errors.history || 'Portfolio history is not available yet. No sample values are shown.'} />
          )}
        </div>

        <div className="rounded-xl border border-line bg-panel p-5 shadow-panel xl:col-span-2">
          <div className="flex items-start justify-between">
            <div>
              <h3 className="font-semibold">Portfolio allocation</h3>
              <p className="mt-1 text-sm text-muted">Current holding values by symbol.</p>
            </div>
            <Briefcase size={18} className="text-gold" />
          </div>
          {loading ? (
            <div className="flex h-64 items-center justify-center text-sm text-muted">Loading holdings…</div>
          ) : allocation.length ? (
            <div className="mt-4 grid grid-cols-1 items-center gap-3 sm:grid-cols-[minmax(0,1fr)_150px]">
              <div className="h-56 min-w-0">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={allocation}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={56}
                      outerRadius={82}
                      paddingAngle={3}
                      stroke="none"
                    >
                      {allocation.map((entry, index) => (
                        <Cell key={entry.name} fill={chartColors[index % chartColors.length]} />
                      ))}
                    </Pie>
                    <Tooltip
                      formatter={(value) => formatCoins(Number(value))}
                      contentStyle={{
                        backgroundColor: '#182943',
                        border: '1px solid #31435A',
                        borderRadius: '8px',
                        color: '#F5F5F5',
                      }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <ul className="space-y-2">
                {allocation.map((holding, index) => (
                  <li key={holding.name} className="flex items-center justify-between gap-2 text-xs">
                    <span className="flex min-w-0 items-center gap-2">
                      <span className="h-2 w-2 shrink-0 rounded-sm" style={{ backgroundColor: chartColors[index % chartColors.length] }} />
                      <span className="truncate text-muted">{holding.name}</span>
                    </span>
                    <span>{formatCoins(holding.value)}</span>
                  </li>
                ))}
              </ul>
            </div>
          ) : (
            <EmptyState message={errors.portfolio || 'No holdings to chart yet.'} />
          )}
        </div>
      </section>

      <section className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-line bg-panel p-5 shadow-panel">
          <div className="flex items-start justify-between">
            <div>
              <h3 className="font-semibold">Market overview</h3>
              <p className="mt-1 text-sm text-muted">Available stocks and their latest movements.</p>
            </div>
            <Link to="/market" className="text-xs font-medium text-gold-light hover:text-gold">Open market</Link>
          </div>
          {errors.market ? (
            <EmptyState message={errors.market} />
          ) : gainers.length ? (
            <ul className="mt-3 divide-y divide-line">
              {gainers.map((stock) => (
                <li key={stock.symbol} className="flex items-center justify-between gap-4 py-3">
                  <Link to={`/market/${encodeURIComponent(stock.symbol)}`} className="min-w-0 truncate text-sm font-medium hover:text-gold-light">
                    {stock.symbol} <span className="ml-1 font-normal text-muted">{stock.name || ''}</span>
                  </Link>
                  <span className={`shrink-0 text-sm ${marketChange(stock) >= 0 ? 'text-positive' : 'text-negative'}`}>
                    {marketChange(stock) >= 0 ? '+' : ''}{marketChange(stock).toFixed(2)}%
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState message="Market data is not available yet." />
          )}
        </div>

        <div className="rounded-xl border border-line bg-panel p-5 shadow-panel">
          <div className="flex items-start justify-between">
            <div>
              <h3 className="font-semibold">Watchlist</h3>
              <p className="mt-1 text-sm text-muted">Stocks you are following.</p>
            </div>
            <Link to="/market" className="text-xs font-medium text-gold-light hover:text-gold">Manage</Link>
          </div>
          {errors.watchlist ? (
            <EmptyState message={errors.watchlist} />
          ) : watchlist.length ? (
            <ul className="mt-3 divide-y divide-line">
              {watchlist.slice(0, 5).map((symbol) => {
                const stock = stocks.find((item) => item.symbol === symbol);
                return (
                  <li key={symbol} className="flex items-center justify-between gap-4 py-3 text-sm">
                    <Link to={`/market/${encodeURIComponent(symbol)}`} className="font-medium hover:text-gold-light">{symbol}</Link>
                    <span className="text-muted">
                      {stock ? formatCoins(Number(stock.price ?? stock.current_price ?? 0)) : '—'}
                    </span>
                  </li>
                );
              })}
            </ul>
          ) : (
            <EmptyState message="Your watchlist is empty." />
          )}
        </div>
      </section>

      <section className="grid grid-cols-1 gap-6 xl:grid-cols-5">
        <div className="overflow-hidden rounded-xl border border-line bg-panel shadow-panel xl:col-span-3">
          <div className="flex items-center justify-between border-b border-line px-5 py-4">
            <div>
              <h3 className="font-semibold">Recent transactions</h3>
              <p className="mt-1 text-sm text-muted">Latest activity from your trade history.</p>
            </div>
            <Clock3 size={18} className="text-gold" />
          </div>
          {errors.trades ? (
            <EmptyState message={errors.trades} />
          ) : recentTrades.length ? (
            <ul className="divide-y divide-line px-5">
              {recentTrades.map((trade) => {
                const side = trade.side || trade.trade_type;
                return (
                <li key={trade.id} className="flex items-center justify-between gap-4 py-3">
                  <div className="flex min-w-0 items-center gap-3">
                    <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${side === 'buy' ? 'bg-positive/10 text-positive' : 'bg-negative/10 text-negative'}`}>
                      {side === 'buy' ? <ArrowDownRight size={17} /> : <ArrowUpRight size={17} />}
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium">{trade.symbol}</p>
                      <p className="text-xs capitalize text-muted">{side} · {trade.quantity} shares</p>
                    </div>
                  </div>
                  <div className="shrink-0 text-right">
                    <p className="text-sm font-medium">{formatCoins(Number(trade.price || 0))}</p>
                    <p className="text-xs text-muted">{trade.timestamp ? new Date(trade.timestamp).toLocaleDateString('en-IN') : '—'}</p>
                  </div>
                </li>
                );
              })}
            </ul>
          ) : (
            <EmptyState message="No transactions yet." />
          )}
        </div>

        <div className="rounded-xl border border-line bg-panel p-5 shadow-panel xl:col-span-2">
          <div className="flex items-start justify-between">
            <div>
              <h3 className="font-semibold">Achievements</h3>
              <p className="mt-1 text-sm text-muted">
                {loading ? 'Loading progress…' : `${unlockedCount} of ${totalAchievements} unlocked`}
              </p>
            </div>
            <Award size={18} className="text-gold" />
          </div>
          {errors.achievements ? (
            <EmptyState message={errors.achievements} />
          ) : recentUnlocks.length ? (
            <ul className="mt-3 divide-y divide-line">
              {recentUnlocks.map((item) => (
                <li key={item.id} className="flex items-center gap-3 py-3">
                  <Award size={16} className="shrink-0 text-gold" />
                  <span className="truncate text-sm">{item.name}</span>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState message="Your unlocked achievements will appear here." />
          )}
          <Link to="/achievements" className="mt-3 inline-flex text-xs font-medium text-gold-light hover:text-gold">
            View all achievements
          </Link>
        </div>
      </section>
    </div>
  );
};

const readAmount = (data, ...keys) => {
  for (const key of keys) {
    if (data?.[key] !== undefined && data[key] !== null) {
      const amount = Number(data[key]);
      return Number.isFinite(amount) ? amount : null;
    }
  }
  return null;
};

const marketChange = (stock) =>
  Number(stock.percent_change ?? stock.change_percent ?? stock.change_pct ?? 0);

const getAchievementList = (data) => {
  if (Array.isArray(data)) return data;
  return data?.achievements || data?.definitions || [];
};

const MetricCard = ({ label, value, detail, icon: Icon, accent = false, positive }) => (
  <div className="rounded-xl border border-line bg-panel p-4 shadow-panel">
    <div className="flex items-start justify-between gap-3">
      <p className="text-sm text-muted">{label}</p>
      <Icon size={18} className={accent ? 'text-gold' : positive === undefined ? 'text-muted' : positive ? 'text-positive' : 'text-negative'} />
    </div>
    <p className={`mt-4 text-xl font-semibold tracking-tight ${accent ? 'text-gold-light' : 'text-ink'}`}>{value}</p>
    <p className="mt-1 text-xs text-muted">{detail}</p>
  </div>
);

const EmptyState = ({ message }) => (
  <div className="flex min-h-40 items-center justify-center px-6 text-center text-sm text-muted">
    {message}
  </div>
);

export default Dashboard;
