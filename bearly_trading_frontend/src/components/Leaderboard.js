import React, { useCallback, useEffect, useState } from 'react';
import { Medal, RefreshCw, Trophy } from 'lucide-react';
import {
  getApiErrorMessage,
  leaderboard,
  MARKET_POLL_INTERVAL_MS,
} from '../services/api';
import CoinAmount from './CoinAmount';
import { formatCoins } from '../utils/currency';

const rankStyles = [
  'border-gold/50 bg-gold/10 text-gold-light',
  'border-line bg-midnight text-ink',
  'border-line bg-midnight text-muted',
];

const Leaderboard = () => {
  const [players, setPlayers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [runningCycle, setRunningCycle] = useState(false);
  const [error, setError] = useState('');
  const [cycleStatus, setCycleStatus] = useState('');

  const loadLeaderboard = useCallback(async () => {
    const response = await leaderboard.getLeaderboard();
    setPlayers(Array.isArray(response.data) ? response.data : []);
  }, []);

  useEffect(() => {
    let active = true;
    let requestId = 0;

    const refreshLeaderboard = async (initial = false) => {
      const currentRequestId = ++requestId;
      try {
        const response = await leaderboard.getLeaderboard();
        if (active && currentRequestId === requestId) {
          setPlayers(Array.isArray(response.data) ? response.data : []);
          setError('');
        }
      } catch (requestError) {
        if (active && currentRequestId === requestId) {
          setError(getApiErrorMessage(requestError, 'Unable to load leaderboard.'));
        }
      } finally {
        if (active && initial) {
          setLoading(false);
        }
      }
    };
    refreshLeaderboard(true);
    const poll = window.setInterval(
      () => refreshLeaderboard(false),
      MARKET_POLL_INTERVAL_MS,
    );

    return () => {
      active = false;
      window.clearInterval(poll);
    };
  }, []);

  const handleBotCycle = async () => {
    setRunningCycle(true);
    setError('');
    setCycleStatus('');
    const cycleKey = `leaderboard-${new Date().toISOString().slice(0, 13)}`;

    try {
      const response = await leaderboard.runBotCycle(cycleKey);
      setCycleStatus(
        response.data?.executed
          ? 'Deterministic bot cycle completed.'
          : 'This hour’s bot cycle has already run.',
      );
      await loadLeaderboard();
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Unable to run the bot cycle.'));
    } finally {
      setRunningCycle(false);
    }
  };

  return (
    <div className="space-y-6">
      <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-sm font-medium text-gold">Community standings</p>
          <h2 className="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">Leaderboard</h2>
          <p className="mt-2 text-sm text-muted">
            Human traders and deterministic simulator bots ranked by verified portfolio value.
          </p>
        </div>
        <button
          type="button"
          onClick={handleBotCycle}
          disabled={runningCycle}
          className="inline-flex w-fit items-center justify-center gap-2 rounded-lg border border-gold/50 bg-gold/10 px-4 py-2.5 text-sm font-medium text-gold-light transition-colors hover:bg-gold/15 disabled:cursor-not-allowed disabled:opacity-60"
        >
          <RefreshCw size={16} className={runningCycle ? 'animate-spin' : ''} />
          {runningCycle ? 'Running bot cycle…' : 'Run hourly bot cycle'}
        </button>
      </section>

      {error && (
        <div role="alert" className="rounded-lg border border-negative/40 bg-negative/10 px-4 py-3 text-sm text-ink">
          Leaderboard could not be loaded: {typeof error === 'string' ? error : 'Request failed.'}
        </div>
      )}
      {cycleStatus && (
        <div role="status" className="rounded-lg border border-positive/40 bg-positive/10 px-4 py-3 text-sm text-ink">
          {cycleStatus}
        </div>
      )}

      <section className="overflow-hidden rounded-xl border border-line bg-panel shadow-panel">
        <div className="flex items-center justify-between border-b border-line px-5 py-4">
          <div>
            <h3 className="font-semibold">Trader rankings</h3>
            <p className="mt-1 text-sm text-muted">
              {loading ? 'Loading standings…' : `${players.length} trader${players.length === 1 ? '' : 's'}`}
            </p>
          </div>
          <Trophy size={20} className="text-gold" />
        </div>

        {loading ? (
          <div className="p-8 text-center text-sm text-muted">Loading leaderboard…</div>
        ) : players.length ? (
          <ol className="divide-y divide-line">
            {players.map((player, index) => {
              const rank = player.rank || index + 1;
              const profit = Number(player.total_profit_loss || 0);
              return (
                <li key={`${player.username}-${player.bot_id || player.user_id || index}`} className="flex items-center gap-3 px-4 py-4 sm:gap-4 sm:px-5">
                  <span
                    className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full border text-sm font-semibold ${
                      rankStyles[rank - 1] || 'border-line bg-midnight text-muted'
                    }`}
                  >
                    {rank <= 3 ? <Medal size={17} /> : rank}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-ink">
                      {player.display_name || player.username || 'Trader'}
                    </p>
                    <p className="mt-0.5 text-xs text-muted">
                      {player.is_bot ? 'Deterministic simulator bot' : 'Trader'}
                    </p>
                    <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs sm:hidden">
                      <span className="text-ink"><CoinAmount value={Number(player.portfolio_value || 0)} iconSize={12} /></span>
                      <span className={profit >= 0 ? 'text-positive' : 'text-negative'}>
                        {profit >= 0 ? '+' : ''}{formatCoins(profit)} · {Number(player.percent_return || 0).toFixed(2)}%
                      </span>
                    </div>
                  </div>
                  <div className="hidden text-right sm:block">
                    <p className="text-sm font-medium text-ink">
                      <CoinAmount value={Number(player.portfolio_value || 0)} />
                    </p>
                    <p className={`mt-0.5 text-xs ${profit >= 0 ? 'text-positive' : 'text-negative'}`}>
                      {profit >= 0 ? '+' : ''}{formatCoins(profit)} · {Number(player.percent_return || 0).toFixed(2)}%
                    </p>
                  </div>
                  <span className="shrink-0 text-xs text-muted">#{rank}</span>
                </li>
              );
            })}
          </ol>
        ) : (
          <div className="p-10 text-center">
            <Trophy size={24} className="mx-auto text-muted" />
            <p className="mt-3 text-sm font-medium">No rankings yet</p>
            <p className="mt-1 text-sm text-muted">Trader standings will appear when accounts have activity.</p>
          </div>
        )}
      </section>

      <p className="text-xs text-muted">
        Bot decisions are deterministic rules, not AI. Portfolio values and returns use the simulated market and exclude wallet top-ups from profit.
      </p>
    </div>
  );
};

export default Leaderboard;
