import React, { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  Home,
  TrendingUp,
  Briefcase,
  BookOpen,
  Trophy,
  LogOut,
  LineChart,
  Wallet,
  Award,
  Settings,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import BearLogo from './BearLogo';

const menuItems = [
  { name: 'Dashboard', path: '/', icon: Home },
  { name: 'Market', path: '/market', icon: LineChart },
  { name: 'Trading', path: '/trading', icon: TrendingUp },
  { name: 'Portfolio', path: '/portfolio', icon: Briefcase },
  { name: 'Wallet', path: '/wallet', icon: Wallet },
  { name: 'Learning', path: '/learning', icon: BookOpen },
  { name: 'Leaderboard', path: '/leaderboard', icon: Trophy },
  { name: 'Achievements', path: '/achievements', icon: Award },
  { name: 'Settings', path: '/settings', icon: Settings },
];

const Sidebar = ({ isOpen = false, onClose = () => {} }) => {
  const location = useLocation();
  const { logout } = useAuth();
  const [logoutError, setLogoutError] = useState('');

  const handleLogout = async () => {
    setLogoutError('');
    try {
      await logout();
    } catch (error) {
      setLogoutError(error.message || 'Unable to sign out.');
    }
  };

  return (
    <>
      {isOpen && (
        <button
          type="button"
          className="fixed inset-0 z-30 bg-black/60 md:hidden"
          onClick={onClose}
          aria-label="Close navigation"
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex h-screen w-64 shrink-0 flex-col border-r border-line bg-midnight transition-transform duration-200 md:sticky md:top-0 md:z-10 md:translate-x-0 ${
          isOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex h-[76px] items-center gap-3 border-b border-line px-5">
          <BearLogo className="h-12 w-12 shrink-0" />
          <div className="min-w-0">
            <p className="truncate text-lg font-semibold tracking-tight text-ink">
              Bearly Trading
            </p>
          </div>
        </div>

        <nav className="flex-1 px-3 py-6" aria-label="Main navigation">
          <p className="mb-3 px-3 text-[11px] font-semibold uppercase tracking-[0.16em] text-muted">
            Workspace
          </p>
          <ul className="space-y-1">
            {menuItems.map(({ name, path, icon: Icon }) => {
              const isActive =
                location.pathname === path ||
                (path !== '/' && location.pathname.startsWith(`${path}/`));
              return (
                <li key={path}>
                  <Link
                    to={path}
                    onClick={onClose}
                    aria-current={isActive ? 'page' : undefined}
                    className={`group relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                      isActive
                        ? 'bg-gold/10 text-gold-light'
                        : 'text-muted hover:bg-panel hover:text-ink'
                    }`}
                  >
                    {isActive && (
                      <span className="absolute inset-y-2 left-0 w-0.5 rounded-full bg-gold" />
                    )}
                    <Icon
                      size={18}
                      strokeWidth={1.8}
                      className={isActive ? 'text-gold' : 'text-muted group-hover:text-gold-light'}
                    />
                    <span>{name}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="border-t border-line p-3">
          {logoutError && (
            <p role="alert" className="mb-2 rounded-md bg-negative/10 px-2 py-2 text-xs text-ink">
              {logoutError}
            </p>
          )}
            <button
              type="button"
              onClick={handleLogout}
              className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium text-muted transition-colors hover:bg-panel hover:text-ink"
            >
              <LogOut size={18} strokeWidth={1.8} />
              <span>Sign out</span>
            </button>
        </div>
      </aside>
    </>
  );
};

export default Sidebar;
