import axios from 'axios';

// Use environment variable for production, fallback to localhost for development
const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const getApiErrorMessage = (error, fallback) => {
  const detail = error.response?.data?.detail;
  if (typeof detail === 'string' && detail) {
    return detail;
  }
  if (Array.isArray(detail)) {
    const messages = detail.map((item) => item?.msg).filter(Boolean);
    if (messages.length) {
      return messages.join('; ');
    }
  }
  return error.message || fallback;
};

// Add authentication token to requests
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export const auth = {
  guest: () => api.post('/users/guest'),
  login: (credentials) => api.post('/users/login', credentials),
  register: (userData) => api.post('/users/register', userData),
  googleLogin: (credential) => api.post('/users/google-login', { credential }),
};

export const trading = {
  executeTrade: (userId, tradeData) => api.post(`/trading/trade/${userId}`, tradeData),
  getTradeHistory: (userId, params = {}) => api.get(`/trading/history/${userId}`, { params }),
};

export const portfolio = {
  getPortfolio: (userId) => api.get(`/portfolio/${userId}`),
  getHistory: (userId, range = '1M') =>
    api.get(`/portfolio/${userId}/history`, { params: { range } }),
};

export const wallet = {
  getWallet: (userId) => api.get(`/wallet/${userId}`),
  getTransactions: (userId) => api.get(`/wallet/${userId}/transactions`),
  getPayments: (userId) => api.get(`/wallet/${userId}/payments`),
  createPaymentOrder: (userId, amount, idempotencyKey) =>
    api.post(
      `/wallet/${userId}/payments/order`,
      { amount },
      { headers: { 'Idempotency-Key': idempotencyKey } },
    ),
  verifyPayment: (userId, payment) =>
    api.post(`/wallet/${userId}/payments/verify`, payment),
  cancelPayment: (userId, orderId) =>
    api.post(`/wallet/${userId}/payments/cancel`, { order_id: orderId }),
};

export const market = {
  getStocks: (params) => api.get('/market/stocks', { params }),
  getStock: (symbol, timeframe = '1D') =>
    api.get(`/market/stocks/${encodeURIComponent(symbol)}`, {
      params: { timeframe },
    }),
  getWatchlist: (userId) => api.get(`/watchlist/${userId}`),
  addToWatchlist: (userId, symbol) =>
    api.post(`/watchlist/${userId}`, { symbol }),
  removeFromWatchlist: (userId, symbol) =>
    api.delete(`/watchlist/${userId}/${encodeURIComponent(symbol)}`),
};

export const leaderboard = {
  getLeaderboard: () => api.get('/leaderboard'),
  runBotCycle: (cycleKey) =>
    api.post(`/leaderboard/cycle/${encodeURIComponent(cycleKey)}`),
};

export const learning = {
  getModules: () => api.get('/learning/modules'),
  getProgress: (userId) => api.get(`/learning/progress/${userId}`),
  completeLesson: (userId, lessonId) =>
    api.post(`/learning/progress/${userId}/lessons/${encodeURIComponent(lessonId)}/complete`),
};

export const achievements = {
  getAchievements: (userId) => api.get(`/achievements/${userId}`),
};

export default api;