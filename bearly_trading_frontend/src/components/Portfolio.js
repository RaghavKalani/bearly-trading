import React, { useEffect, useMemo, useState } from 'react';
import {
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
} from 'recharts';
import { Briefcase, CircleDollarSign } from 'lucide-react';
import {
  getApiErrorMessage,
  MARKET_POLL_INTERVAL_MS,
  portfolio,
  wallet,
} from '../services/api';
import CoinAmount from './CoinAmount';
import { formatCoins } from '../utils/currency';

const chartColors = ['#C9A451', '#E0BD70', '#71839D', '#65B88A', '#8CA1BC'];

const Portfolio = () => {
  const [holdings, setHoldings] = useState([]);
  const [walletData, setWalletData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [walletError, setWalletError] = useState('');

  useEffect(() => {
    let active = true;
    let requestId = 0;

    const fetchPortfolio = async (initial = false) => {
      const currentRequestId = ++requestId;
      if (initial) setLoading(true);
      try {
        const [portfolioResult, walletResult] = await Promise.allSettled([
          portfolio.getPortfolio(),
          wallet.getWallet(),
        ]);
        if (active && currentRequestId === requestId) {
          if (portfolioResult.status === 'fulfilled') {
            setHoldings(Array.isArray(portfolioResult.value.data) ? portfolioResult.value.data : []);
            setError('');
          } else {
            setError(getApiErrorMessage(portfolioResult.reason, 'Unable to load your portfolio.'));
          }
          if (walletResult.status === 'fulfilled') {
            setWalletData(walletResult.value.data);
            setWalletError('');
          } else {
            setWalletError(getApiErrorMessage(walletResult.reason, 'Unable to load wallet totals.'));
          }
        }
      } catch (requestError) {
        if (active && currentRequestId === requestId) {
          setError(getApiErrorMessage(requestError, 'Unable to load your portfolio.'));
        }
      } finally {
        if (active && initial) {
          setLoading(false);
        }
      }
    };

    fetchPortfolio(true);
    const poll = window.setInterval(
      () => fetchPortfolio(false),
      MARKET_POLL_INTERVAL_MS,
    );
    return () => {
      active = false;
      window.clearInterval(poll);
    };
  }, []);

  const totalValue = holdings.reduce(
    (total, holding) => total + Number(holding.total_value || 0),
    0,
  );
  const availableCash = readAmount(walletData, 'available_cash', 'balance');
  const portfolioValue = readAmount(walletData, 'portfolio_value');
  const totalProfitLoss = readAmount(walletData, 'total_profit_loss', 'total_pnl');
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

  return (
    <div className="space-y-6">
      <section>
        <p className="text-sm font-medium text-gold">Account overview</p>
        <h2 className="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">Portfolio</h2>
        <p className="mt-2 text-sm text-muted">
          Current holdings and market values returned by your account.
        </p>
      </section>

      {(error || walletError) && (
        <div role="alert" className="rounded-lg border border-negative/40 bg-negative/10 px-4 py-3 text-sm text-ink">
          {[error, walletError].filter(Boolean).join(' ')}
        </div>
      )}

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <SummaryCard
          label="Portfolio value"
          value={loading ? 'Loading…' : portfolioValue === null ? 'Unavailable' : <CoinAmount value={portfolioValue} />}
          detail="Available cash and holdings"
          icon={CircleDollarSign}
          accent
        />
        <SummaryCard
          label="Available virtual cash"
          value={loading ? 'Loading…' : availableCash === null ? 'Unavailable' : <CoinAmount value={availableCash} />}
          detail="Virtual in-app simulation units"
          icon={CircleDollarSign}
        />
        <SummaryCard
          label="Holdings market value"
          value={loading ? 'Loading…' : error ? 'Unavailable' : <CoinAmount value={totalValue} />}
          detail="Current value of open positions"
          icon={Briefcase}
        />
        <SummaryCard
          label="Total profit / loss"
          value={loading ? 'Loading…' : totalProfitLoss === null ? 'Unavailable' : <CoinAmount value={totalProfitLoss} />}
          detail="Since account funding"
          icon={CircleDollarSign}
        />
        <SummaryCard
          label="Open positions"
          value={loading || error ? '—' : holdings.length}
          detail="Distinct assets currently held"
          icon={Briefcase}
        />
      </section>

      <section className="grid grid-cols-1 gap-6 xl:grid-cols-5">
        <div className="rounded-xl border border-line bg-panel p-5 shadow-panel xl:col-span-2">
          <h3 className="font-semibold">Asset allocation</h3>
          <p className="mt-1 text-sm text-muted">Share of current holdings by market value.</p>
          {loading ? (
            <div className="flex h-64 items-center justify-center text-sm text-muted">
              Loading allocation…
            </div>
          ) : allocation.length ? (
            <>
              <div className="mt-4 h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={allocation}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={58}
                      outerRadius={86}
                      paddingAngle={3}
                      stroke="none"
                    >
                      {allocation.map((holding, index) => (
                        <Cell key={holding.name} fill={chartColors[index % chartColors.length]} />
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
                  <li key={holding.name} className="flex items-center justify-between text-sm">
                    <span className="flex items-center gap-2 text-muted">
                      <span
                        className="h-2.5 w-2.5 rounded-sm"
                        style={{ backgroundColor: chartColors[index % chartColors.length] }}
                      />
                      {holding.name}
                    </span>
                    <span>{formatCoins(holding.value)}</span>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <div className="flex h-64 items-center justify-center px-6 text-center text-sm text-muted">
              No positions to chart yet.
            </div>
          )}
        </div>

        <div className="overflow-hidden rounded-xl border border-line bg-panel shadow-panel xl:col-span-3">
          <div className="border-b border-line px-5 py-4">
            <h3 className="font-semibold">Holdings</h3>
            <p className="mt-1 text-sm text-muted">Current market value and position-level performance.</p>
          </div>
          {loading ? (
            <div className="p-8 text-center text-sm text-muted">Loading holdings…</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[760px] text-left text-sm">
                <thead className="bg-midnight text-xs uppercase tracking-wide text-muted">
                  <tr>
                    <th className="px-5 py-3 font-medium">Asset</th>
                    <th className="px-5 py-3 text-right font-medium">Quantity</th>
                    <th className="px-5 py-3 text-right font-medium">Current price</th>
                    <th className="px-5 py-3 text-right font-medium">Cost basis</th>
                    <th className="px-5 py-3 text-right font-medium">Market value</th>
                    <th className="px-5 py-3 text-right font-medium">Profit / loss</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {holdings.map((holding) => (
                    <tr key={holding.symbol} className="text-ink transition-colors hover:bg-midnight/60">
                      <td className="px-5 py-4 font-medium">{holding.symbol}</td>
                      <td className="px-5 py-4 text-right text-muted">{holding.quantity}</td>
                      <td className="px-5 py-4 text-right">
                        {formatCoins(Number(holding.current_price || 0))}
                      </td>
                      <td className="px-5 py-4 text-right text-muted">
                        {holding.cost_basis === undefined
                          ? '—'
                          : formatCoins(Number(holding.cost_basis) * Number(holding.quantity))}
                      </td>
                      <td className="px-5 py-4 text-right font-medium">
                        {formatCoins(Number(holding.total_value || 0))}
                      </td>
                      <td className={`px-5 py-4 text-right font-medium ${
                        Number(holding.unrealized_profit_loss || 0) >= 0 ? 'text-positive' : 'text-negative'
                      }`}>
                        {holding.unrealized_profit_loss === undefined
                          ? '—'
                          : formatCoins(Number(holding.unrealized_profit_loss))}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!holdings.length && (
                <div className="px-5 py-12 text-center text-sm text-muted">
                  No holdings yet. Your positions will appear here after your first trade.
                </div>
              )}
            </div>
          )}
        </div>
      </section>

      <p className="text-xs text-muted">
        All displayed amounts are virtual Coins used only for simulated paper trading.
      </p>
    </div>
  );
};

const SummaryCard = ({ label, value, detail, icon: Icon, accent = false }) => (
  <div className="rounded-xl border border-line bg-panel p-5 shadow-panel">
    <div className="flex items-start justify-between gap-3">
      <p className="text-sm text-muted">{label}</p>
      <Icon size={18} className={accent ? 'text-gold' : 'text-muted'} />
    </div>
    <p className={`mt-4 text-2xl font-semibold ${accent ? 'text-gold-light' : 'text-ink'}`}>{value}</p>
    <p className="mt-1 text-xs text-muted">{detail}</p>
  </div>
);

const readAmount = (data, ...keys) => {
  for (const key of keys) {
    if (data?.[key] !== undefined && data[key] !== null) {
      const value = Number(data[key]);
      return Number.isFinite(value) ? value : null;
    }
  }
  return null;
};

export default Portfolio;
