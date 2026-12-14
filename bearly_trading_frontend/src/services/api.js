import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';
export const MARKET_POLL_INTERVAL_MS = 5000;
let csrfToken = '';
export const setCsrfToken = (token) => {
  csrfToken = token || '';
};

const api = axios.create({
  baseURL: API_URL,
  headers: { 'Content-Type': 'application/json' },
  withCredentials: true,
});

const notifyWalletUpdated = () => {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new Event('bearly:wallet-updated'));
  }
};

api.interceptors.request.use((config) => {
  if (csrfToken && !['get', 'head', 'options'].includes((config.method || 'get').toLowerCase())) {
    config.headers['X-CSRF-Token'] = csrfToken;
  }
  return config;
});

api.interceptors.response.use(
  (response) => {
    if (response.data?.csrf_token) setCsrfToken(response.data.csrf_token);
    return response;
  },
  (error) => {
    const url = error.config?.url || '';
    const publicAuthEndpoint = /\/api\/auth\/(login|register|forgot-password|reset-password)$/.test(url);
    if (error.response?.status === 401) {
      setCsrfToken('');
      if (!publicAuthEndpoint && !url.endsWith('/api/auth/me') && typeof window !== 'undefined') {
        window.dispatchEvent(new Event('bearly:session-expired'));
      }
    }
    return Promise.reject(error);
  },
);

export const getApiErrorMessage = (error, fallback) => {
  const detail = error.response?.data?.detail;
  if (typeof detail === 'string' && detail) return detail;
  if (Array.isArray(detail)) {
    const messages = detail.map((item) => item?.msg?.replace(/^Value error, /, '')).filter(Boolean);
    if (messages.length) return messages.join('; ');
  }
  return error.message || fallback;
};

export const auth = {
  me: () => api.get('/api/auth/me'),
  login: (credentials) => api.post('/api/auth/login', credentials),
  register: (userData) => api.post('/api/auth/register', userData),
  logout: () => api.post('/api/auth/logout'),
  logoutAll: () => api.post('/api/auth/logout-all'),
  changePassword: (body) => api.post('/api/auth/change-password', body),
  forgotPassword: (email) => api.post('/api/auth/forgot-password', { email }),
};

export const users = {
  me: () => api.get('/api/users/me'),
  updateMe: (body) => api.patch('/api/users/me', body),
  requestDeletion: () => api.post('/api/users/me/request-deletion', { confirm: true }),
};

export const trading = {
  executeTrade: async (tradeData) => {
    const response = await api.post('/trading/trade', tradeData);
    notifyWalletUpdated();
    return response;
  },
  getTradeHistory: (params = {}) => api.get('/trading/history', { params }),
};

export const portfolio = {
  getPortfolio: () => api.get('/portfolio/me'),
  getHistory: () => api.get('/portfolio/me/history'),
};

export const wallet = {
  getWallet: () => api.get('/wallet/me'),
  getTransactions: () => api.get('/wallet/me/transactions'),
  getPayments: () => api.get('/wallet/me/payments'),
  createPaymentOrder: (amount, idempotencyKey) =>
    api.post(
      '/wallet/me/payments/order',
      { amount },
      { headers: { 'Idempotency-Key': idempotencyKey } },
    ),
  verifyPayment: async (payment) => {
    const response = await api.post('/wallet/me/payments/verify', payment);
    notifyWalletUpdated();
    return response;
  },
  cancelPayment: (orderId) => api.post('/wallet/me/payments/cancel', { order_id: orderId }),
};

export const market = {
  getState: () => api.get('/market/status'),
  getStocks: (params) => api.get('/market/stocks', { params }),
  getStock: (symbol, timeframe = '1D') =>
    api.get(`/market/stocks/${encodeURIComponent(symbol)}`, { params: { timeframe } }),
  getWatchlist: () => api.get('/watchlist/me'),
  addToWatchlist: (symbol) => api.post('/watchlist/me', { symbol }),
  removeFromWatchlist: (symbol) => api.delete(`/watchlist/me/${encodeURIComponent(symbol)}`),
};

export const leaderboard = {
  getLeaderboard: () => api.get('/leaderboard'),
  runBotCycle: (cycleKey) => api.post(`/leaderboard/cycle/${encodeURIComponent(cycleKey)}`),
};

export const learning = {
  getModules: () => api.get('/learning/modules'),
  getProgress: () => api.get('/learning/progress/me'),
  completeLesson: (lessonId) =>
    api.post(`/learning/progress/me/lessons/${encodeURIComponent(lessonId)}/complete`),
};

export const achievements = {
  getAchievements: () => api.get('/achievements/me'),
};

export default api;
