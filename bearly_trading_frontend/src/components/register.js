import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import BearLogo from './BearLogo';

const Register = () => {
  const [formData, setFormData] = useState({
    email: '',
    password: '',
    confirmPassword: '',
    username: ''
  });
  const [error, setError] = useState('');
  const { register } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (formData.password !== formData.confirmPassword) {
      setError('Passwords do not match');
      return;
    }
    try {
      await register({
        email: formData.email,
        password: formData.password,
        username: formData.username
      });
      navigate('/');
    } catch (err) {
      setError(typeof err === 'string' ? err : err.message || 'Registration failed.');
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-navy px-4 py-10">
      <div className="w-full max-w-md rounded-2xl border border-line bg-midnight p-6 shadow-panel sm:p-8">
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
            <label htmlFor="register-username" className="mb-2 block text-sm font-medium text-muted">Username</label>
            <input
              id="register-username"
              type="text"
              value={formData.username}
              onChange={(e) => setFormData({...formData, username: e.target.value})}
              className="w-full rounded-lg border-line bg-navy px-3 py-2.5 text-ink placeholder:text-muted/70 focus:border-gold focus:ring-gold"
              required
            />
          </div>
          <div>
            <label htmlFor="register-email" className="mb-2 block text-sm font-medium text-muted">Email</label>
            <input
              id="register-email"
              type="email"
              value={formData.email}
              onChange={(e) => setFormData({...formData, email: e.target.value})}
              className="w-full rounded-lg border-line bg-navy px-3 py-2.5 text-ink placeholder:text-muted/70 focus:border-gold focus:ring-gold"
              required
            />
          </div>
          <div>
            <label htmlFor="register-password" className="mb-2 block text-sm font-medium text-muted">Password</label>
            <input
              id="register-password"
              type="password"
              value={formData.password}
              onChange={(e) => setFormData({...formData, password: e.target.value})}
              className="w-full rounded-lg border-line bg-navy px-3 py-2.5 text-ink focus:border-gold focus:ring-gold"
              required
            />
          </div>
          <div>
            <label htmlFor="register-confirm-password" className="mb-2 block text-sm font-medium text-muted">Confirm password</label>
            <input
              id="register-confirm-password"
              type="password"
              value={formData.confirmPassword}
              onChange={(e) => setFormData({...formData, confirmPassword: e.target.value})}
              className="w-full rounded-lg border-line bg-navy px-3 py-2.5 text-ink focus:border-gold focus:ring-gold"
              required
            />
          </div>
          <button type="submit" className="w-full rounded-lg bg-gold px-4 py-3 text-sm font-semibold text-navy transition-colors hover:bg-gold-light">
            Create account
          </button>
        </form>
        <p className="mt-5 text-center text-sm text-muted">
          Already registered?{' '}
          <button type="button" onClick={() => navigate('/login')} className="font-medium text-gold-light hover:text-gold">
            Sign in
          </button>
        </p>
      </div>
    </div>
  );
};

export default Register;