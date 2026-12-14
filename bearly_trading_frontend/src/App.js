import React, { useEffect, useState } from 'react';
import {
  BrowserRouter as Router,
  Navigate,
  Route,
  Routes,
  useLocation,
} from 'react-router-dom';
import { Menu, X } from 'lucide-react';
import { AuthProvider, useAuth } from './context/AuthContext';
import { getApiErrorMessage, wallet } from './services/api';
import Login from './components/Login';
import Signup from './components/register';
import ForgotPassword from './components/ForgotPassword';
import Sidebar from './components/Sidebar';
import Dashboard from './components/Dashboard';
import Trading from './components/Trading';
import Portfolio from './components/Portfolio';
import Learning from './components/Learning';
import Leaderboard from './components/Leaderboard';
import Market from './components/Market';
import StockDetails from './components/StockDetails';
import Wallet from './components/Wallet';
import Achievements from './components/Achievements';
import Settings from './components/Settings';
import CoinAmount from './components/CoinAmount';

const routeTitles = {
  '/': 'Dashboard',
  '/dashboard': 'Dashboard',
  '/market': 'Market',
  '/trading': 'Trading',
  '/portfolio': 'Portfolio',
  '/wallet': 'Wallet',
  '/learning': 'Learning',
  '/leaderboard': 'Leaderboard',
  '/achievements': 'Achievements',
  '/settings': 'Settings',
};

const PrivateRoute = ({ children }) => {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-navy text-muted">
        <div className="flex items-center gap-3">
          <span className="h-2 w-2 animate-pulse rounded-full bg-gold" />
          <span>Loading your workspace…</span>
        </div>
      </div>
    );
  }

  return user
    ? children
    : <Navigate to="/login" replace state={{ from: location }} />;
};

const PublicOnlyRoute = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-navy text-muted">
        <div className="flex items-center gap-3">
          <span className="h-2 w-2 animate-pulse rounded-full bg-gold" />
          <span>Checking your session…</span>
        </div>
      </div>
    );
  }
  return user ? <Navigate to="/" replace /> : children;
};

const AppShell = () => {
  const { user } = useAuth();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [walletBalance, setWalletBalance] = useState(null);
  const [walletError, setWalletError] = useState('');
  const title =
    location.pathname.startsWith('/market/')
      ? 'Stock details'
      : routeTitles[location.pathname] || 'Dashboard';
  const displayName = user?.display_name || user?.full_name || 'Trader';
  const initials = displayName
    .split(/\s+/)
    .map((part) => part[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  useEffect(() => {
    let active = true;
    let requestId = 0;
    const loadWalletBalance = async () => {
      const currentRequestId = ++requestId;
      try {
        const response = await wallet.getWallet();
        if (active && currentRequestId === requestId) {
          setWalletBalance(response.data?.available_cash ?? null);
          setWalletError('');
        }
      } catch (error) {
        if (active && currentRequestId === requestId) {
          setWalletBalance(null);
          setWalletError(getApiErrorMessage(error, 'Unable to load your virtual Coins balance.'));
        }
      }
    };

    window.addEventListener('bearly:wallet-updated', loadWalletBalance);
    loadWalletBalance();
    return () => {
      active = false;
      window.removeEventListener('bearly:wallet-updated', loadWalletBalance);
    };
  }, []);

  return (
    <div className="min-h-screen bg-navy text-ink md:flex">
      <Sidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-20 flex h-[76px] items-center justify-between border-b border-line bg-midnight/95 px-4 backdrop-blur sm:px-6 lg:px-8">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen((open) => !open)}
              className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-line text-muted transition hover:border-gold/60 hover:text-gold md:hidden"
              aria-label={sidebarOpen ? 'Close navigation' : 'Open navigation'}
              aria-expanded={sidebarOpen}
            >
              {sidebarOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
            <div className="min-w-0">
              <p className="text-xs font-medium uppercase tracking-[0.18em] text-muted">
                Bearly Trading
              </p>
              <h1 className="truncate text-lg font-semibold sm:text-xl">{title}</h1>
            </div>
          </div>

          <div className="flex items-center gap-3 sm:gap-5">
            <div
              className="hidden items-center text-sm text-muted sm:flex"
              title={walletError || 'Available virtual Coins balance'}
              aria-label={walletError ? `Wallet balance unavailable: ${walletError}` : 'Available virtual Coins balance'}
              aria-live="polite"
            >
              <CoinAmount value={walletBalance} className="whitespace-nowrap font-medium text-ink" />
            </div>
            <div className="flex items-center gap-2.5 border-l border-line pl-3 sm:pl-5">
              <div className="flex h-9 w-9 items-center justify-center rounded-full border border-gold/50 bg-panel text-xs font-semibold text-gold-light">
                {initials}
              </div>
              <div className="hidden min-w-0 sm:block">
                <p className="max-w-36 truncate text-sm font-medium">{displayName}</p>
                <p className="text-xs text-muted">Account</p>
              </div>
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-screen-2xl p-4 sm:p-6 lg:p-8">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/market" element={<Market />} />
            <Route path="/market/:symbol" element={<StockDetails />} />
            <Route path="/trading" element={<Trading />} />
            <Route path="/portfolio" element={<Portfolio />} />
            <Route path="/wallet" element={<Wallet />} />
            <Route path="/learning" element={<Learning />} />
            <Route path="/learning/:moduleId" element={<Learning />} />
            <Route path="/leaderboard" element={<Leaderboard />} />
            <Route path="/achievements" element={<Achievements />} />
            <Route path="/settings" element={<Settings />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
          <p className="mt-8 border-t border-line pt-4 text-xs leading-5 text-muted">
            Coins are virtual in-app simulation units, not legal tender, deposits, investments, or withdrawable cash. No INR conversion is implied. Simulated trading results are not actual financial returns.
          </p>
        </main>
      </div>
    </div>
  );
};

function App() {
  return (
    <AuthProvider>
      <Router>
        <Routes>
          <Route
            path="/login"
            element={<PublicOnlyRoute><Login /></PublicOnlyRoute>}
          />
          <Route
            path="/signup"
            element={<PublicOnlyRoute><Signup /></PublicOnlyRoute>}
          />
          <Route
            path="/register"
            element={<Navigate to="/signup" replace />}
          />
          <Route
            path="/forgot-password"
            element={<PublicOnlyRoute><ForgotPassword /></PublicOnlyRoute>}
          />
          <Route
            path="/*"
            element={
              <PrivateRoute>
                <AppShell />
              </PrivateRoute>
            }
          />
        </Routes>
      </Router>
    </AuthProvider>
  );
}

export default App;
