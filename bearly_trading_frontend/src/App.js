import React, { useState } from 'react';
import {
  BrowserRouter as Router,
  Navigate,
  Route,
  Routes,
  useLocation,
} from 'react-router-dom';
import { Activity, Menu, X } from 'lucide-react';
import { AuthProvider, useAuth } from './context/AuthContext';
import Login from './components/Login';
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
import Register from './components/register';

const routeTitles = {
  '/': 'Dashboard',
  '/market': 'Market',
  '/trading': 'Trading',
  '/portfolio': 'Portfolio',
  '/wallet': 'Wallet',
  '/learning': 'Learning',
  '/leaderboard': 'Leaderboard',
  '/achievements': 'Achievements',
};

const PrivateRoute = ({ children }) => {
  const { user, loading, authError, isGuestMode } = useAuth();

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

  if (isGuestMode) {
    if (authError) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-navy px-4 text-ink">
          <div className="max-w-lg rounded-xl border border-line bg-midnight p-6 text-center shadow-panel">
            <h1 className="text-xl font-semibold">Guest mode is unavailable</h1>
            <p className="mt-2 text-muted">{authError}</p>
            <p className="mt-2 text-sm text-muted">
              Start the backend with ALLOW_GUEST_MODE=true and reload this page.
            </p>
          </div>
        </div>
      );
    }

    return children;
  }

  return user ? children : <Navigate to="/login" replace />;
};

const AppShell = () => {
  const { user, isGuestMode } = useAuth();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const title =
    location.pathname.startsWith('/market/')
      ? 'Stock details'
      : routeTitles[location.pathname] || 'Dashboard';
  const displayName = user?.username || (isGuestMode ? 'Guest' : 'Trader');
  const initials = displayName
    .split(/\s+/)
    .map((part) => part[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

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
            <div className="hidden items-center gap-2 text-sm text-muted sm:flex">
              <Activity size={16} className="text-gold" />
              <span>Paper trading</span>
            </div>
            <div className="flex items-center gap-2.5 border-l border-line pl-3 sm:pl-5">
              <div className="flex h-9 w-9 items-center justify-center rounded-full border border-gold/50 bg-panel text-xs font-semibold text-gold-light">
                {initials}
              </div>
              <div className="hidden min-w-0 sm:block">
                <p className="max-w-36 truncate text-sm font-medium">{displayName}</p>
                <p className="text-xs text-muted">{isGuestMode ? 'Guest account' : 'Account'}</p>
              </div>
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-screen-2xl p-4 sm:p-6 lg:p-8">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/market" element={<Market />} />
            <Route path="/market/:symbol" element={<StockDetails />} />
            <Route path="/trading" element={<Trading />} />
            <Route path="/portfolio" element={<Portfolio />} />
            <Route path="/wallet" element={<Wallet />} />
            <Route path="/learning" element={<Learning />} />
            <Route path="/learning/:moduleId" element={<Learning />} />
            <Route path="/leaderboard" element={<Leaderboard />} />
            <Route path="/achievements" element={<Achievements />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </div>
  );
};

function App() {
  const isGuestMode = process.env.NODE_ENV === 'development';

  return (
    <AuthProvider>
      <Router>
        <Routes>
          <Route
            path="/login"
            element={isGuestMode ? <Navigate to="/" replace /> : <Login />}
          />
          <Route
            path="/register"
            element={isGuestMode ? <Navigate to="/" replace /> : <Register />}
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
