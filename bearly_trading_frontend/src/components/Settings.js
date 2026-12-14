import React, { useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { auth, getApiErrorMessage, users } from '../services/api';

const Settings = () => {
  const { updateAccount, changePassword, logoutAll, requestDeletion } = useAuth();
  const [account, setAccount] = useState(null);
  const [session, setSession] = useState(null);
  const [profile, setProfile] = useState({ full_name: '', display_name: '', bio: '' });
  const [password, setPassword] = useState({
    current_password: '',
    new_password: '',
    confirm_password: '',
  });
  const [confirmDeletion, setConfirmDeletion] = useState(false);
  const [loading, setLoading] = useState(true);
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPassword, setSavingPassword] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    let active = true;
    Promise.all([users.me(), auth.me()])
      .then(([accountResponse, sessionResponse]) => {
        if (!active) return;
        const accountData = accountResponse.data;
        setAccount(accountData);
        setSession(sessionResponse.data.current_session);
        setProfile({
          full_name: accountData.full_name || '',
          display_name: accountData.display_name || '',
          bio: accountData.bio || '',
        });
      })
      .catch((requestError) => {
        if (active) setError(getApiErrorMessage(requestError, 'Unable to load account settings.'));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const saveProfile = async (event) => {
    event.preventDefault();
    setError('');
    setNotice('');
    setSavingProfile(true);
    try {
      const updated = await updateAccount(profile);
      setAccount((current) => ({ ...current, ...updated }));
      setNotice('Profile details saved.');
    } catch (requestError) {
      setError(requestError.message || 'Unable to save profile details.');
    } finally {
      setSavingProfile(false);
    }
  };

  const savePassword = async (event) => {
    event.preventDefault();
    setError('');
    setNotice('');
    setSavingPassword(true);
    try {
      const result = await changePassword(password);
      setNotice(result.message);
    } catch (requestError) {
      setError(requestError.message || 'Unable to change your password.');
    } finally {
      setSavingPassword(false);
    }
  };

  const handleLogoutAll = async () => {
    setError('');
    try {
      await logoutAll();
    } catch (requestError) {
      setError(requestError.message || 'Unable to sign out all sessions.');
    }
  };

  const handleDeletionRequest = async () => {
    setError('');
    setNotice('');
    try {
      const result = await requestDeletion();
      setNotice(result.message);
      setConfirmDeletion(false);
    } catch (requestError) {
      setError(requestError.message || 'Unable to record the deletion request.');
    }
  };

  if (loading) {
    return <div className="rounded-xl border border-line bg-panel p-8 text-center text-sm text-muted">Loading account settings…</div>;
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <section>
        <p className="text-sm font-medium text-gold">Your account</p>
        <h2 className="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">Settings</h2>
        <p className="mt-2 text-sm text-muted">Manage profile and sign-in security.</p>
      </section>

      {error && (
        <div role="alert" className="rounded-lg border border-negative/40 bg-negative/10 px-4 py-3 text-sm text-ink">
          {error}
        </div>
      )}
      {notice && (
        <div role="status" className="rounded-lg border border-positive/40 bg-positive/10 px-4 py-3 text-sm text-ink">
          {notice}
        </div>
      )}

      <section className="rounded-xl border border-line bg-panel p-5 shadow-panel sm:p-6">
        <h3 className="font-semibold">Profile settings</h3>
        <form onSubmit={saveProfile} className="mt-5 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="text-sm text-muted">
              Full name
              <input
                type="text"
                value={profile.full_name}
                onChange={(event) => setProfile((current) => ({ ...current, full_name: event.target.value }))}
                maxLength={120}
                required
                className="mt-2 w-full rounded-lg border-line bg-midnight px-3 py-2.5 text-ink focus:border-gold focus:ring-gold"
              />
            </label>
            <label className="text-sm text-muted">
              Display name
              <input
                type="text"
                value={profile.display_name}
                onChange={(event) => setProfile((current) => ({ ...current, display_name: event.target.value }))}
                maxLength={80}
                required
                className="mt-2 w-full rounded-lg border-line bg-midnight px-3 py-2.5 text-ink focus:border-gold focus:ring-gold"
              />
            </label>
          </div>
          <label className="block text-sm text-muted">
            Bio
            <textarea
              value={profile.bio}
              onChange={(event) => setProfile((current) => ({ ...current, bio: event.target.value }))}
              maxLength={500}
              rows={3}
              className="mt-2 w-full rounded-lg border-line bg-midnight px-3 py-2.5 text-ink focus:border-gold focus:ring-gold"
            />
          </label>
          <div className="grid gap-3 text-sm sm:grid-cols-2">
            <AccountFact label="Email address" value={account?.email || 'Unavailable'} />
            <AccountFact label="Email verification" value={account?.email_verified ? 'Verified' : 'Not verified'} />
          </div>
          <p className="text-xs leading-5 text-muted">
            Email verification is not currently available because email delivery is not configured. Your email cannot be changed here.
          </p>
          <button
            type="submit"
            disabled={savingProfile}
            className="rounded-lg bg-gold px-4 py-2.5 text-sm font-semibold text-navy hover:bg-gold-light disabled:opacity-60"
          >
            {savingProfile ? 'Saving…' : 'Save profile'}
          </button>
        </form>
      </section>

      <section className="rounded-xl border border-line bg-panel p-5 shadow-panel sm:p-6">
        <h3 className="font-semibold">Account information</h3>
        <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
          <AccountFact label="User ID" value={account?.id || 'Unavailable'} />
          <AccountFact
            label="Account created"
            value={account?.created_at ? new Date(account.created_at).toLocaleDateString() : 'Not recorded for this account'}
          />
          <AccountFact label="Account status" value={account?.account_status || 'Unavailable'} />
          <AccountFact label="Email status" value={account?.email_verified ? 'Verified' : 'Verification unavailable'} />
        </dl>
      </section>

      <section className="rounded-xl border border-line bg-panel p-5 shadow-panel sm:p-6">
        <h3 className="font-semibold">Security</h3>
        <div className="mt-3 rounded-lg border border-line bg-midnight p-4 text-sm">
          <p className="font-medium">Current session</p>
          <p className="mt-2 text-muted">
            Started {session?.created_at ? new Date(session.created_at).toLocaleString() : 'Unavailable'}
          </p>
          <p className="mt-1 text-muted">
            Expires {session?.expires_at ? new Date(session.expires_at).toLocaleString() : 'Unavailable'}
          </p>
        </div>
        <form onSubmit={savePassword} className="mt-5 space-y-4">
          <h4 className="text-sm font-medium">Change password</h4>
          <label className="block text-sm text-muted">
            Current password
            <input
              type="password"
              autoComplete="current-password"
              value={password.current_password}
              onChange={(event) => setPassword((current) => ({ ...current, current_password: event.target.value }))}
              className="mt-2 w-full rounded-lg border-line bg-midnight px-3 py-2.5 text-ink focus:border-gold focus:ring-gold"
              required
            />
          </label>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="text-sm text-muted">
              New password
              <input
                type="password"
                autoComplete="new-password"
                value={password.new_password}
                onChange={(event) => setPassword((current) => ({ ...current, new_password: event.target.value }))}
                className="mt-2 w-full rounded-lg border-line bg-midnight px-3 py-2.5 text-ink focus:border-gold focus:ring-gold"
                required
              />
            </label>
            <label className="text-sm text-muted">
              Confirm new password
              <input
                type="password"
                autoComplete="new-password"
                value={password.confirm_password}
                onChange={(event) => setPassword((current) => ({ ...current, confirm_password: event.target.value }))}
                className="mt-2 w-full rounded-lg border-line bg-midnight px-3 py-2.5 text-ink focus:border-gold focus:ring-gold"
                required
              />
            </label>
          </div>
          <p className="text-xs text-muted">Use at least 8 characters, one uppercase letter, and one special character. Changing it signs out all devices.</p>
          <button
            type="submit"
            disabled={savingPassword}
            className="rounded-lg border border-gold/50 px-4 py-2.5 text-sm font-medium text-gold-light hover:bg-gold/10 disabled:opacity-60"
          >
            {savingPassword ? 'Changing…' : 'Change password'}
          </button>
        </form>
        <div className="mt-5 border-t border-line pt-5">
          <button
            type="button"
            onClick={handleLogoutAll}
            className="rounded-lg border border-line px-4 py-2.5 text-sm font-medium text-muted hover:bg-midnight hover:text-ink"
          >
            Sign out all devices
          </button>
          <p className="mt-2 text-xs text-muted">This also ends your current session.</p>
        </div>
      </section>

      <section className="rounded-xl border border-negative/30 bg-panel p-5 shadow-panel sm:p-6">
        <h3 className="font-semibold">Account deletion request</h3>
        <p className="mt-2 text-sm leading-6 text-muted">
          This records a request for review; it does not immediately delete your account or trading history.
        </p>
        <label className="mt-4 flex items-start gap-2 text-sm text-muted">
          <input
            type="checkbox"
            checked={confirmDeletion}
            onChange={(event) => setConfirmDeletion(event.target.checked)}
            className="mt-1 rounded border-line bg-navy text-gold focus:ring-gold"
          />
          <span>I explicitly confirm that I want to submit an account deletion request.</span>
        </label>
        <button
          type="button"
          disabled={!confirmDeletion}
          onClick={handleDeletionRequest}
          className="mt-4 rounded-lg border border-negative/50 px-4 py-2.5 text-sm font-medium text-ink hover:bg-negative/10 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Submit deletion request
        </button>
      </section>
    </div>
  );
};

const AccountFact = ({ label, value }) => (
  <div>
    <dt className="text-xs text-muted">{label}</dt>
    <dd className="mt-1 break-words font-medium text-ink">{value}</dd>
  </div>
);

export default Settings;
