import React, { useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { getApiErrorMessage, trading } from '../services/api';

const formatCurrency = (value) =>
  new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format(Number(value || 0));

const TradeHistory = ({ refreshKey = 0 }) => {
  const { user } = useAuth();
  const userId = user?.id ?? user?.user_id;
  const [trades, setTrades] = useState([]);
  const [side, setSide] = useState('all');
  const [symbol, setSymbol] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    const fetchTradeHistory = async () => {
      if (!userId) {
        setError('Your account could not be identified.');
        setTrades([]);
        setLoading(false);
        return;
      }
      setLoading(true);
      try {
        const response = await trading.getTradeHistory(userId, {
          side,
          symbol: symbol.trim().toUpperCase(),
          ...(startDate ? { start_date: startDate } : {}),
          ...(endDate ? { end_date: endDate } : {}),
        });
        if (active) {
          setTrades(response.data || []);
          setError('');
        }
      } catch (requestError) {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Unable to load trade history.'));
        }
      } finally {
        if (active) setLoading(false);
      }
    };
    fetchTradeHistory();
    return () => {
      active = false;
    };
  }, [userId, side, symbol, startDate, endDate, refreshKey]);

  const totalTraded = trades.reduce(
    (total, trade) => total + Number(trade.total_value || trade.price * trade.quantity || 0),
    0,
  );

  return (
    <div>
      <div className="grid grid-cols-1 gap-3 border-b border-line p-4 sm:grid-cols-2 lg:grid-cols-4">
        <label className="text-xs text-muted">
          Side
          <select
            value={side}
            onChange={(event) => setSide(event.target.value)}
            className="mt-1 block w-full rounded-lg border-line bg-midnight px-3 py-2 text-sm text-ink focus:border-gold focus:ring-gold"
          >
            <option value="all">All activity</option>
            <option value="buy">Buys</option>
            <option value="sell">Sells</option>
          </select>
        </label>
        <label className="text-xs text-muted">
          Symbol
          <input
            value={symbol}
            onChange={(event) => setSymbol(event.target.value)}
            placeholder="Any symbol"
            className="mt-1 block w-full rounded-lg border-line bg-midnight px-3 py-2 text-sm text-ink placeholder:text-muted/70 focus:border-gold focus:ring-gold"
          />
        </label>
        <label className="text-xs text-muted">
          From
          <input
            type="date"
            value={startDate}
            onChange={(event) => setStartDate(event.target.value)}
            className="mt-1 block w-full rounded-lg border-line bg-midnight px-3 py-2 text-sm text-ink focus:border-gold focus:ring-gold"
          />
        </label>
        <label className="text-xs text-muted">
          To
          <input
            type="date"
            value={endDate}
            onChange={(event) => setEndDate(event.target.value)}
            className="mt-1 block w-full rounded-lg border-line bg-midnight px-3 py-2 text-sm text-ink focus:border-gold focus:ring-gold"
          />
        </label>
      </div>
      {error && (
        <p role="alert" className="border-b border-negative/40 bg-negative/10 px-4 py-3 text-sm text-ink">
          {typeof error === 'string' ? error : 'Unable to load trade history.'}
        </p>
      )}
      {loading ? (
        <div className="p-5 text-sm text-muted">Loading trade history…</div>
      ) : (
        <>
          <div className="flex items-center justify-between border-b border-line px-4 py-3 text-xs text-muted">
            <span>{trades.length} trades</span>
            <span>Total traded: {formatCurrency(totalTraded)}</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm">
              <thead className="bg-midnight text-xs uppercase tracking-wide text-muted">
                <tr>
                  <th className="px-4 py-3 font-medium">Date</th>
                  <th className="px-4 py-3 font-medium">Stock</th>
                  <th className="px-4 py-3 font-medium">Side</th>
                  <th className="px-4 py-3 text-right font-medium">Qty</th>
                  <th className="px-4 py-3 text-right font-medium">Price</th>
                  <th className="px-4 py-3 text-right font-medium">Total</th>
                  <th className="px-4 py-3 text-right font-medium">Realized P/L</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {trades.map((trade) => (
                  <tr key={trade.id} className="text-ink transition-colors hover:bg-midnight/60">
                    <td className="whitespace-nowrap px-4 py-3 text-muted">
                      {new Date(trade.timestamp).toLocaleString('en-IN', {
                        year: 'numeric',
                        month: 'short',
                        day: 'numeric',
                        hour: '2-digit',
                        minute: '2-digit',
                      })}
                    </td>
                    <td className="px-4 py-3">
                      <span className="block font-semibold">{trade.symbol}</span>
                      <span className="text-xs text-muted">{trade.name || trade.symbol}</span>
                    </td>
                    <td className={`px-4 py-3 capitalize ${trade.side === 'buy' ? 'text-positive' : 'text-negative'}`}>
                      {trade.side}
                    </td>
                    <td className="px-4 py-3 text-right">{trade.quantity}</td>
                    <td className="px-4 py-3 text-right">{formatCurrency(trade.price)}</td>
                    <td className="px-4 py-3 text-right">{formatCurrency(trade.total_value)}</td>
                    <td className={`px-4 py-3 text-right ${Number(trade.realized_profit) >= 0 ? 'text-positive' : 'text-negative'}`}>
                      {trade.side === 'sell' ? formatCurrency(trade.realized_profit) : '—'}
                    </td>
                    <td className="px-4 py-3">
                      <span className="rounded-full border border-line px-2 py-1 text-xs text-muted">
                        {trade.status || 'completed'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!trades.length && (
            <div className="px-4 py-8 text-center text-sm text-muted">
              {error ? 'Trade history is unavailable.' : 'No trade history matches these filters.'}
            </div>
          )}
        </>
      )}
    </div>
  );
};

export default TradeHistory;
