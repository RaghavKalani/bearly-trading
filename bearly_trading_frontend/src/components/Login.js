import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { GoogleLogin } from '@react-oauth/google';
import BearLogo from './BearLogo';

const Login = () => {
  const [error, setError] = useState('');
  const { googleLogin } = useAuth();
  const navigate = useNavigate();

  const handleGoogleSuccess = async (credentialResponse) => {
    try {
      setError('');
      await googleLogin(credentialResponse.credential);
      navigate('/');
    } catch (err) {
      setError(typeof err === 'string' ? err : err.message || 'Failed to login with Google');
    }
  };

  const handleGoogleError = () => {
    setError('Google login failed. Please try again.');
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-navy px-4 py-10">
      <div className="w-full max-w-md rounded-2xl border border-line bg-midnight p-7 shadow-panel sm:p-9">
        <div className="flex flex-col items-center text-center">
          <BearLogo className="h-16 w-16" />
          <p className="mt-5 text-xs font-semibold uppercase tracking-[0.2em] text-gold">
            Bearly Trading
          </p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-ink">
            Welcome back
          </h1>
          <p className="mt-2 text-sm leading-6 text-muted">
            Sign in securely with your Google account to continue to your trading workspace.
          </p>
        </div>

        {error && (
          <div role="alert" className="mt-6 rounded-lg border border-negative/40 bg-negative/10 p-3 text-center text-sm text-ink">
            {error}
          </div>
        )}

        <div className="mt-8 rounded-xl border border-line bg-navy/70 p-4">
          <div className="flex justify-center">
            <GoogleLogin
              onSuccess={handleGoogleSuccess}
              onError={handleGoogleError}
              theme="filled_black"
              size="large"
              text="continue_with"
              width="280"
            />
          </div>
        </div>

        <div className="mt-6 border-t border-line pt-5 text-center">
          <p className="text-sm text-muted">
            Secure authentication powered by Google
          </p>
          <p className="mt-2 text-xs leading-5 text-muted">
            Your password is never shared with Bearly Trading.
          </p>
          <p className="mt-4 text-sm text-muted">
            New to Bearly Trading?{' '}
            <Link to="/register" className="font-medium text-gold-light hover:text-gold">
              Create an account
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
};

export default Login;