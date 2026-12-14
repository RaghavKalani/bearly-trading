import React, { useEffect, useRef, useState } from 'react';
import {
  getApiErrorMessage,
  MARKET_POLL_INTERVAL_MS,
  market,
  portfolio,
  trading,
  wallet,
} from '../services/api';
import TradeHistory from './TradeHistory';
import CoinAmount from './CoinAmount';
import { formatCoins } from '../utils/currency';

const Trading = () => {
  const [orderData, setOrderData] = useState({
    symbol: '',
    quantity: '',
    side: 'buy'
  });
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [stockOptions, setStockOptions] = useState([]);
  const [account, setAccount] = useState(null);
  const [holdings, setHoldings] = useState([]);
  const [refreshKey, setRefreshKey] = useState(0);
  const idempotencyKey = useRef(null);
  const selectedStock = stockOptions.find(
    (stock) => stock.symbol === orderData.symbol.trim().toUpperCase(),
  );
  const quantity = Number(orderData.quantity || 0);

  useEffect(() => {
    let active = true;
    let requestId = 0;
    const fetchStocks = async () => {
      const currentRequestId = ++requestId;
      try {
        const response = await market.getStocks({
          q: orderData.symbol.trim(),
          page: 1,
          page_size: 10,
          sort_by: 'symbol',
          order: 'asc',
        });
        if (active && currentRequestId === requestId) {
          setStockOptions(response.data?.stocks || []);
        }
      } catch (requestError) {
        if (active && currentRequestId === requestId) {
          setError(getApiErrorMessage(requestError, 'Unable to search the stock universe.'));
        }
      }
    };
    const timer = window.setTimeout(fetchStocks, 250);
    const poll = window.setInterval(fetchStocks, MARKET_POLL_INTERVAL_MS);
    return () => {
      active = false;
      window.clearTimeout(timer);
      window.clearInterval(poll);
    };
  }, [orderData.symbol]);

  useEffect(() => {
    let active = true;
    const fetchAccount = async () => {
      const [walletResult, holdingsResult] = await Promise.allSettled([
        wallet.getWallet(),
        portfolio.getPortfolio(),
      ]);
      if (active) {
        if (walletResult.status === 'fulfilled') setAccount(walletResult.value.data);
        if (holdingsResult.status === 'fulfilled') {
          setHoldings(Array.isArray(holdingsResult.value.data) ? holdingsResult.value.data : []);
        }
      }
    };
    fetchAccount();
    const poll = window.setInterval(fetchAccount, MARKET_POLL_INTERVAL_MS);
    return () => {
      active = false;
      window.clearInterval(poll);
    };
  }, [refreshKey]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');

    const shareCount = Number(orderData.quantity);
    if (!Number.isInteger(shareCount) || shareCount <= 0) {
      setError('Quantity must be a positive whole number.');
      return;
    }
    if (!selectedStock) {
      setError('Choose a listed stock from the search results.');
      return;
    }

    try {
      idempotencyKey.current ||= window.crypto.randomUUID();
      await trading.executeTrade({
        symbol: selectedStock.symbol,
        quantity: shareCount,
        trade_type: orderData.side,
        order_type: 'market',
        idempotency_key: idempotencyKey.current,
      });
      setSuccess(`Order submitted for ${selectedStock.symbol} (${orderData.side}).`);
      setOrderData((current) => ({ ...current, quantity: '' }));
      idempotencyKey.current = null;
      setRefreshKey((current) => current + 1);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to place trade.'));
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
      <div>
        <div className="mb-6">
          <p className="text-sm font-medium text-gold">Market execution</p>
          <h2 className="mt-1 text-2xl font-semibold">Place an order</h2>
        </div>
        {error && (
          <div role="alert" className="mb-4 rounded-lg border border-negative/40 bg-negative/10 px-4 py-3 text-sm text-ink">
            {error}
          </div>
        )}
        {success && (
          <div role="status" className="mb-4 rounded-lg border border-positive/40 bg-positive/10 px-4 py-3 text-sm text-ink">
            {success}
          </div>
        )}
        <form onSubmit={handleSubmit} className="rounded-xl border border-line bg-panel p-5 shadow-panel sm:p-6">
          <div className="space-y-4">
            <div>
              <label htmlFor="trade-symbol" className="mb-2 block text-sm font-medium text-muted">Symbol</label>
              <input
                id="trade-symbol"
                type="text"
                value={orderData.symbol}
                onChange={(e) => {
                  idempotencyKey.current = null;
                  setOrderData({...orderData, symbol: e.target.value.toUpperCase()});
                }}
                placeholder="Search NSE ticker or company"
                className="w-full rounded-lg border-line bg-midnight px-3 py-2.5 text-ink placeholder:text-muted/70 focus:border-gold focus:ring-gold"
                required
              />
              {stockOptions.length > 0 && orderData.symbol && !selectedStock && (
                <ul className="mt-2 max-h-48 overflow-auto rounded-lg border border-line bg-midnight">
                  {stockOptions.map((stock) => (
                    <li key={stock.symbol}>
                      <button
                        type="button"
                        onClick={() => {
                          idempotencyKey.current = null;
                          setOrderData((current) => ({ ...current, symbol: stock.symbol }));
                        }}
                        className="flex w-full items-center justify-between px-3 py-2 text-left text-sm hover:bg-panel"
                      >
                        <span className="font-medium">{stock.symbol}</span>
                        <span className="ml-3 truncate text-xs text-muted">{stock.name}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              {selectedStock && (
                <p className="mt-2 text-xs text-muted">
                  {selectedStock.name} · {selectedStock.sector} · {formatCoins(selectedStock.current_price)}
                </p>
              )}
            </div>
            <div>
              <label htmlFor="trade-quantity" className="mb-2 block text-sm font-medium text-muted">Quantity</label>
              <input
                id="trade-quantity"
                type="number"
                value={orderData.quantity}
                onChange={(e) => {
                  idempotencyKey.current = null;
                  setOrderData({...orderData, quantity: e.target.value});
                }}
                placeholder="Number of shares"
                className="w-full rounded-lg border-line bg-midnight px-3 py-2.5 text-ink placeholder:text-muted/70 focus:border-gold focus:ring-gold"
                min="1"
                required
              />
            </div>
            <div>
              <p className="mb-2 text-sm font-medium text-muted">Order type</p>
              <p className="rounded-lg border border-line bg-midnight px-3 py-2.5 text-sm text-ink">
                Market order
              </p>
            </div>
            <div className="rounded-lg border border-line bg-midnight p-3 text-sm">
              <p className="text-xs text-muted">Available virtual cash</p>
              <p className="mt-1 font-medium">
                {account ? <CoinAmount value={account.available_cash} /> : 'Loading account…'}
              </p>
              <p className="mt-3 text-xs text-muted">Estimated order value</p>
              <p className="mt-1 font-medium text-gold-light">
                {selectedStock && quantity > 0 ? <CoinAmount value={selectedStock.current_price * quantity} /> : '—'}
              </p>
              <p className="mt-3 text-xs text-muted">
                Current holding: {holdings.find((holding) => holding.symbol === selectedStock?.symbol)?.quantity || 0} shares
              </p>
            </div>
            <div>
              <label htmlFor="trade-side" className="mb-2 block text-sm font-medium text-muted">Side</label>
              <select
                id="trade-side"
                value={orderData.side}
                onChange={(e) => {
                  idempotencyKey.current = null;
                  setOrderData({...orderData, side: e.target.value});
                }}
                className="w-full rounded-lg border-line bg-midnight px-3 py-2.5 text-ink focus:border-gold focus:ring-gold"
              >
                <option value="buy">Buy</option>
                <option value="sell">Sell</option>
              </select>
            </div>
            <button
              type="submit"
              className="w-full rounded-lg bg-gold px-4 py-3 text-sm font-semibold text-navy transition-colors hover:bg-gold-light focus-visible:outline-gold"
            >
              Submit {orderData.side} order
            </button>
            <p className="text-xs leading-5 text-muted">
              Orders are submitted to the paper-trading backend. The current API executes market prices and does not expose limit-order behavior.
            </p>
          </div>
        </form>
      </div>
      <div>
        <div className="mb-6">
          <p className="text-sm font-medium text-gold">Account activity</p>
          <h2 className="mt-1 text-2xl font-semibold">Trade history</h2>
        </div>
        <div className="overflow-hidden rounded-xl border border-line bg-panel shadow-panel">
          <TradeHistory refreshKey={refreshKey} />
        </div>
      </div>
    </div>
  );
};

export default Trading;