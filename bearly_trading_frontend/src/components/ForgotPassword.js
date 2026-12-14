import React from 'react';
import { Link } from 'react-router-dom';
import BearLogo from './BearLogo';

const ForgotPassword = () => (
  <div className="flex min-h-screen items-center justify-center bg-navy px-4 py-10">
    <div className="w-full max-w-md rounded-2xl border border-line bg-midnight p-7 text-center shadow-panel sm:p-9">
      <BearLogo className="mx-auto h-16 w-16" />
      <p className="mt-5 text-xs font-semibold uppercase tracking-[0.2em] text-gold">Bearly Trading</p>
      <h1 className="mt-2 text-2xl font-semibold text-ink">Password recovery</h1>
      <p className="mt-4 text-sm leading-6 text-muted">
        Email-based password recovery is not available yet. No reset email or link has been sent.
      </p>
      <Link
        to="/login"
        className="mt-7 inline-flex w-full justify-center rounded-lg border border-gold/50 px-4 py-3 text-sm font-medium text-gold-light transition-colors hover:bg-gold/10"
      >
        Return to sign in
      </Link>
    </div>
  </div>
);

export default ForgotPassword;
