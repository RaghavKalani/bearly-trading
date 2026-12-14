import React, { useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import BearLogo from './BearLogo';

const Login = () => {
  const { login, authError } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login(email, password, rememberMe);
      navigate(location.state?.from?.pathname || '/', { replace: true });
    } catch (requestError) {
      setError(requestError.message || 'Sign-in failed. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-navy px-4 py-10">
      <div className="w-full max-w-md rounded-2xl border border-line bg-midnight p-7 shadow-panel sm:p-9">
        <div className="flex flex-col items-center text-center">
          <BearLogo className="h-16 w-16" />
          <p className="mt-5 text-xs font-semibold uppercase tracking-[0.2em] text-gold">
            Bearly Trading
          </p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-ink">Welcome back</h1>
          <p className="mt-2 text-sm leading-6 text-muted">
            Sign in to your account to continue your simulated trading.
          </p>
        </div>

        {(error || authError) && (
          <div role="alert" className="mt-6 rounded-lg border border-negative/40 bg-negative/10 p-3 text-sm text-ink">
            {error || authError}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-7 space-y-4">
          <div>
            <label htmlFor="login-email" className="mb-2 block text-sm font-medium text-muted">
              Email address
            </label>
            <input
              id="login-email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className="w-full rounded-lg border-line bg-navy px-3 py-2.5 text-ink placeholder:text-muted/70 focus:border-gold focus:ring-gold"
              required
            />
          </div>
          <div>
            <label htmlFor="login-password" className="mb-2 block text-sm font-medium text-muted">
              Password
            </label>
            <div className="relative">
              <input
                id="login-password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className="w-full rounded-lg border-line bg-navy px-3 py-2.5 pr-11 text-ink focus:border-gold focus:ring-gold"
                required
              />
              <button
                type="button"
                onClick={() => setShowPassword((visible) => !visible)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                className="absolute inset-y-0 right-0 inline-flex w-11 items-center justify-center text-muted hover:text-ink"
              >
                {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
              </button>
            </div>
          </div>
          <div className="flex items-center justify-between gap-3 text-sm">
            <label className="inline-flex items-center gap-2 text-muted">
              <input
                type="checkbox"
                checked={rememberMe}
                onChange={(event) => setRememberMe(event.target.checked)}
                className="rounded border-line bg-navy text-gold focus:ring-gold"
              />
              Remember me
            </label>
            <Link to="/forgot-password" className="font-medium text-gold-light hover:text-gold">
              Forgot password?
            </Link>
          </div>
          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-gold px-4 py-3 text-sm font-semibold text-navy transition-colors hover:bg-gold-light disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? 'Signing in…' : 'Sign in'}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-muted">
          New to Bearly Trading?{' '}
          <Link to="/signup" className="font-medium text-gold-light hover:text-gold">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
};

export default Login;
