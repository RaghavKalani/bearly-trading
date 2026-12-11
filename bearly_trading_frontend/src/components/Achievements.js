import React, { useEffect, useMemo, useState } from 'react';
import { Award, Lock, Sparkles } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { achievements, getApiErrorMessage } from '../services/api';

const rarityStyles = {
  common: 'border-line bg-midnight text-muted',
  uncommon: 'border-positive/30 bg-positive/10 text-positive',
  rare: 'border-sky-400/30 bg-sky-400/10 text-sky-300',
  epic: 'border-violet-400/30 bg-violet-400/10 text-violet-300',
  legendary: 'border-gold/40 bg-gold/10 text-gold-light',
};

const Achievements = () => {
  const { user } = useAuth();
  const userId = user?.id ?? user?.user_id;
  const [data, setData] = useState(null);
  const [filter, setFilter] = useState('All');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;

    const loadAchievements = async () => {
      if (!userId) {
        setError('Your account could not be identified. Please sign in again.');
        setLoading(false);
        return;
      }
      try {
        const response = await achievements.getAchievements(userId);
        if (active) {
          setData(response.data);
          setError('');
        }
      } catch (requestError) {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Unable to load achievements.'));
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };

    loadAchievements();
    return () => {
      active = false;
    };
  }, [userId]);

  const definitions = useMemo(
    () => (Array.isArray(data) ? data : data?.achievements || data?.definitions || []),
    [data],
  );
  const unlockedCount =
    data?.unlocked ??
    data?.unlocked_count ??
    definitions.filter((achievement) => achievement.unlocked || achievement.unlocked_at).length;
  const totalCount = data?.total ?? data?.total_count ?? definitions.length;
  const points =
    data?.achievement_points ??
    data?.points_earned ??
    data?.total_points ??
    definitions.reduce(
    (total, achievement) =>
      total + (achievement.unlocked || achievement.unlocked_at ? Number(achievement.points || 0) : 0),
    0,
  );
  const completion = totalCount ? Math.round((unlockedCount / totalCount) * 100) : 0;
  const categories = useMemo(
    () => ['All', ...new Set(definitions.map((achievement) => achievement.category).filter(Boolean))],
    [definitions],
  );
  const filtered = filter === 'All'
    ? definitions
    : definitions.filter((achievement) => achievement.category === filter);

  return (
    <div className="space-y-6">
      <section>
        <p className="text-sm font-medium text-gold">Progress worth celebrating</p>
        <h2 className="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">Achievements</h2>
        <p className="mt-2 text-sm text-muted">
          Milestones are earned from verified activity across your account.
        </p>
      </section>

      {error && (
        <div role="alert" className="rounded-lg border border-negative/40 bg-negative/10 px-4 py-3 text-sm text-ink">
          {error}
        </div>
      )}

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <SummaryCard label="Unlocked" value={loading ? '—' : `${unlockedCount} / ${totalCount}`} />
        <SummaryCard label="Completion" value={loading ? '—' : `${completion}%`} />
        <SummaryCard label="Achievement points" value={loading ? '—' : points} accent />
      </section>

      <div className="h-2 overflow-hidden rounded-full bg-midnight" aria-label={`${completion}% complete`}>
        <div
          className="h-full rounded-full bg-gold transition-[width] duration-300"
          style={{ width: `${completion}%` }}
        />
      </div>

      <div className="flex flex-wrap gap-2" role="group" aria-label="Filter achievements by category">
        {categories.map((category) => (
          <button
            type="button"
            key={category}
            onClick={() => setFilter(category)}
            className={`rounded-full border px-3 py-1.5 text-xs font-medium transition-colors ${
              filter === category
                ? 'border-gold bg-gold/10 text-gold-light'
                : 'border-line bg-midnight text-muted hover:border-gold/50 hover:text-ink'
            }`}
          >
            {category}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="rounded-xl border border-line bg-panel p-8 text-center text-sm text-muted">
          Loading achievements…
        </div>
      ) : filtered.length ? (
        <section className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((achievement) => {
            const unlocked = Boolean(achievement.unlocked || achievement.unlocked_at);
            const rarity = String(achievement.rarity || 'common').toLowerCase();
            const current = Number(
              achievement.progress?.current ?? achievement.current_progress ?? 0,
            );
            const target = Number(achievement.progress?.target ?? achievement.target ?? 0);
            const progress = target > 0
              ? Math.min(100, Math.round((current / target) * 100))
              : Number(
                  achievement.progress_percentage ??
                    (typeof achievement.progress === 'number' ? achievement.progress : 0),
                );
            const hidden = Boolean(achievement.is_secret) && !unlocked;

            return (
              <article
                key={achievement.id}
                className={`rounded-xl border p-5 shadow-panel ${
                  unlocked ? 'border-gold/35 bg-panel' : 'border-line bg-midnight/80'
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <span
                    className={`flex h-10 w-10 items-center justify-center rounded-lg border ${
                      unlocked ? 'border-gold/35 bg-gold/10 text-gold' : 'border-line bg-panel text-muted'
                    }`}
                  >
                    {unlocked ? <Award size={19} /> : hidden ? <Lock size={18} /> : <Sparkles size={18} />}
                  </span>
                  <span className={`rounded-full border px-2.5 py-1 text-[11px] font-medium capitalize ${rarityStyles[rarity] || rarityStyles.common}`}>
                    {rarity}
                  </span>
                </div>
                <h3 className={`mt-4 font-semibold ${unlocked ? 'text-ink' : 'text-muted'}`}>
                  {hidden ? 'Secret achievement' : achievement.name}
                </h3>
                <p className="mt-1 min-h-10 text-sm leading-5 text-muted">
                  {hidden ? 'Unlock this achievement to reveal its details.' : achievement.description}
                </p>
                <div className="mt-4 flex items-center justify-between gap-3 text-xs text-muted">
                  <span>{achievement.category}</span>
                  <span>{Number(achievement.points || 0)} points</span>
                </div>
                {!unlocked && !hidden && (
                  target > 0 ||
                  achievement.progress_percentage !== undefined ||
                  typeof achievement.progress === 'number'
                ) && (
                  <div className="mt-4">
                    <div className="mb-1.5 flex justify-between text-xs text-muted">
                      <span>Progress</span>
                      <span>{target > 0 ? `${current} / ${target}` : `${progress}%`}</span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-navy">
                      <div className="h-full rounded-full bg-gold" style={{ width: `${progress}%` }} />
                    </div>
                  </div>
                )}
                {unlocked && achievement.unlocked_at && (
                  <p className="mt-4 border-t border-line pt-3 text-xs text-gold-light">
                    Unlocked {new Date(achievement.unlocked_at).toLocaleDateString()}
                  </p>
                )}
              </article>
            );
          })}
        </section>
      ) : (
        <div className="rounded-xl border border-line bg-panel p-8 text-center text-sm text-muted">
          No achievements are available.
        </div>
      )}
    </div>
  );
};

const SummaryCard = ({ label, value, accent = false }) => (
  <div className="rounded-xl border border-line bg-panel p-5 shadow-panel">
    <p className="text-sm text-muted">{label}</p>
    <p className={`mt-3 text-2xl font-semibold ${accent ? 'text-gold-light' : 'text-ink'}`}>{value}</p>
  </div>
);

export default Achievements;
