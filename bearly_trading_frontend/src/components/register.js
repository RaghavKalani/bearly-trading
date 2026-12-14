import React, { useMemo, useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import BearLogo from './BearLogo';

const Signup = () => {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [formData, setFormData] = useState({
    fullName: '',
    email: '',
    password: '',
    confirmPassword: '',
    termsAccepted: false,
  });
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const passwordChecks = useMemo(() => [
    { label: 'At least 8 characters', valid: formData.password.length >= 8 },
    { label: 'At least one uppercase letter', valid: /[A-Z]/.test(formData.password) },
    { label: 'At least one special character', valid: /[^A-Za-z0-9\s]/.test(formData.password) },
  ], [formData.password]);
  const strength = passwordChecks.filter((check) => check.valid).length;

  const update = (field) => (event) => {
    setFormData((current) => ({ ...current, [field]: event.target.value }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError('');
    if (formData.password !== formData.confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    const failedRequirement = passwordChecks.find((check) => !check.valid);
    if (failedRequirement) {
      setError(`Password must contain ${failedRequirement.label.toLowerCase()}.`);
      return;
    }
    if (!formData.termsAccepted) {
      setError('You must accept the Terms and Conditions.');
      return;
    }

    setSubmitting(true);
    try {
      await register({
        full_name: formData.fullName,
        email: formData.email,
        password: formData.password,
        confirm_password: formData.confirmPassword,
        terms_accepted: formData.termsAccepted,
      });
      navigate('/', { replace: true });
    } catch (requestError) {
      setError(requestError.message || 'Account creation failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-navy px-4 py-10">
      <div className="w-full max-w-lg rounded-2xl border border-line bg-midnight p-6 shadow-panel sm:p-8">
        <div className="mb-6 flex items-center gap-3">
          <BearLogo className="h-12 w-12 shrink-0" />
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-gold">Bearly Trading</p>
            <h1 className="mt-1 text-2xl font-semibold text-ink">Create an account</h1>
          </div>
        </div>
        {error && (
          <div role="alert" className="mb-4 rounded-lg border border-negative/40 bg-negative/10 p-3 text-sm text-ink">
            {error}
          </div>
        )}
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="signup-full-name" className="mb-2 block text-sm font-medium text-muted">Full name</label>
            <input
              id="signup-full-name"
              type="text"
              autoComplete="name"
              value={formData.fullName}
              onChange={update('fullName')}
              maxLength={120}
              className="w-full rounded-lg border-line bg-navy px-3 py-2.5 text-ink focus:border-gold focus:ring-gold"
              required
            />
          </div>
          <div>
            <label htmlFor="signup-email" className="mb-2 block text-sm font-medium text-muted">Email address</label>
            <input
              id="signup-email"
              type="email"
              autoComplete="email"
              value={formData.email}
              onChange={update('email')}
              className="w-full rounded-lg border-line bg-navy px-3 py-2.5 text-ink focus:border-gold focus:ring-gold"
              required
            />
          </div>
          <div>
            <label htmlFor="signup-password" className="mb-2 block text-sm font-medium text-muted">Password</label>
            <div className="relative">
              <input
                id="signup-password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="new-password"
                value={formData.password}
                onChange={update('password')}
                className="w-full rounded-lg border-line bg-navy px-3 py-2.5 pr-11 text-ink focus:border-gold focus:ring-gold"
                required
              />
              <button
                type="button"
                onClick={() => setShowPassword((visible) => !visible)}
                aria-label={showPassword ? 'Hide passwords' : 'Show passwords'}
                className="absolute inset-y-0 right-0 inline-flex w-11 items-center justify-center text-muted hover:text-ink"
              >
                {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
              </button>
            </div>
            <div className="mt-3" aria-label={`Password strength: ${strength} of 3 requirements met`}>
              <div className="flex gap-1">
                {[1, 2, 3].map((level) => (
                  <span
                    key={level}
                    className={`h-1.5 flex-1 rounded-full ${strength >= level ? 'bg-gold' : 'bg-line'}`}
                  />
                ))}
              </div>
              <ul className="mt-2 space-y-1 text-xs text-muted">
                {passwordChecks.map((check) => (
                  <li key={check.label} className={check.valid ? 'text-positive' : undefined}>
                    {check.valid ? '✓' : '•'} {check.label}
                  </li>
                ))}
              </ul>
            </div>
          </div>
          <div>
            <label htmlFor="signup-confirm-password" className="mb-2 block text-sm font-medium text-muted">
              Confirm password
            </label>
            <input
              id="signup-confirm-password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="new-password"
              value={formData.confirmPassword}
              onChange={update('confirmPassword')}
              className="w-full rounded-lg border-line bg-navy px-3 py-2.5 text-ink focus:border-gold focus:ring-gold"
              required
            />
          </div>
          <label className="flex items-start gap-2 text-sm leading-5 text-muted">
            <input
              type="checkbox"
              checked={formData.termsAccepted}
              onChange={(event) => setFormData((current) => ({
                ...current,
                termsAccepted: event.target.checked,
              }))}
              className="mt-1 rounded border-line bg-navy text-gold focus:ring-gold"
              required
            />
            <span>I accept the Terms and Conditions and understand that trading uses virtual simulation coins.</span>
          </label>
          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-gold px-4 py-3 text-sm font-semibold text-navy transition-colors hover:bg-gold-light disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? 'Creating account…' : 'Create account'}
          </button>
        </form>
        <p className="mt-5 text-center text-sm text-muted">
          Already registered?{' '}
          <Link to="/login" className="font-medium text-gold-light hover:text-gold">Sign in</Link>
        </p>
      </div>
    </div>
  );
};

export default Signup;
