import React, { useEffect, useState } from 'react';
import { ArrowDownLeft, ArrowUpRight, Plus, Wallet as WalletIcon } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { getApiErrorMessage, wallet } from '../services/api';

const quickAmounts = [1000, 5000, 10000, 25000];
const RAZORPAY_CHECKOUT_URL = 'https://checkout.razorpay.com/v1/checkout.js';

const loadRazorpayCheckout = () =>
  new Promise((resolve, reject) => {
    if (window.Razorpay) {
      resolve();
      return;
    }
    const script = document.createElement('script');
    script.src = RAZORPAY_CHECKOUT_URL;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error('Razorpay Checkout could not be loaded.'));
    document.body.appendChild(script);
  });

const makeIdempotencyKey = () => {
  if (window.crypto?.randomUUID) return window.crypto.randomUUID();
  const randomBytes = new Uint8Array(16);
  window.crypto.getRandomValues(randomBytes);
  return Array.from(randomBytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
};

const formatCurrency = (value) =>
  new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format(value);

const readAmount = (data, ...keys) => {
  for (const key of keys) {
    if (data?.[key] !== undefined && data[key] !== null) {
      const value = Number(data[key]);
      return Number.isFinite(value) ? value : null;
    }
  }
  return null;
};

const Wallet = () => {
  const { user } = useAuth();
  const userId = user?.id ?? user?.user_id;
  const [walletData, setWalletData] = useState(null);
  const [transactions, setTransactions] = useState([]);
  const [payments, setPayments] = useState([]);
  const [amount, setAmount] = useState('');
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const loadWallet = async () => {
    if (!userId) {
      setError('Your account could not be identified. Please sign in again.');
      setLoading(false);
      return;
    }
    try {
      const [walletResponse, transactionResponse, paymentResponse] = await Promise.all([
        wallet.getWallet(userId),
        wallet.getTransactions(userId),
        wallet.getPayments(userId),
      ]);
      setWalletData(walletResponse.data);
      setTransactions(Array.isArray(transactionResponse.data) ? transactionResponse.data : []);
      setPayments(Array.isArray(paymentResponse.data) ? paymentResponse.data : []);
      setError('');
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Unable to load your virtual wallet.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    const fetchWallet = async () => {
      if (!userId) {
        setError('Your account could not be identified. Please sign in again.');
        setLoading(false);
        return;
      }
      try {
        const [walletResponse, transactionResponse, paymentResponse] = await Promise.all([
          wallet.getWallet(userId),
          wallet.getTransactions(userId),
          wallet.getPayments(userId),
        ]);
        if (active) {
          setWalletData(walletResponse.data);
          setTransactions(Array.isArray(transactionResponse.data) ? transactionResponse.data : []);
          setPayments(Array.isArray(paymentResponse.data) ? paymentResponse.data : []);
          setError('');
        }
      } catch (requestError) {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Unable to load your virtual wallet.'));
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    fetchWallet();
    return () => {
      active = false;
    };
  }, [userId]);

  const handleTopUp = async (event) => {
    event.preventDefault();
    setError('');
    setSuccess('');
    const parsedAmount = Number(amount);
    if (!Number.isFinite(parsedAmount) || parsedAmount < 1 || parsedAmount > 100000) {
      setError('Enter an amount from ₹1 to ₹1,00,000.');
      return;
    }
    if (!userId) {
      setError('Your account could not be identified. Please sign in again.');
      return;
    }

    setSubmitting(true);
    try {
      const orderResponse = await wallet.createPaymentOrder(
        userId,
        parsedAmount,
        makeIdempotencyKey(),
      );
      const order = orderResponse.data;
      await loadRazorpayCheckout();
      let verified = false;
      const checkout = new window.Razorpay({
        key: order.key_id,
        amount: order.amount,
        currency: order.currency,
        order_id: order.order_id,
        name: 'Bearly Trading',
        description: 'Credits for simulated trading only',
        theme: { color: '#C9A451' },
        handler: async (result) => {
          verified = true;
          setError('');
          try {
            const verification = await wallet.verifyPayment(userId, {
              order_id: result.razorpay_order_id,
              payment_id: result.razorpay_payment_id,
              signature: result.razorpay_signature,
            });
            if (verification.data?.credited) {
              setSuccess(`${formatCurrency(parsedAmount)} in virtual credits was verified and added.`);
            } else {
              setSuccess('Payment received by the provider; virtual credits remain pending server confirmation.');
            }
            setLoading(true);
            await loadWallet();
          } catch (requestError) {
            setError(getApiErrorMessage(requestError, 'Payment could not be verified. No credits were added.'));
          } finally {
            setSubmitting(false);
          }
        },
        modal: {
          ondismiss: async () => {
            if (!verified) {
              try {
                await wallet.cancelPayment(userId, order.order_id);
                setError('Checkout was closed. No virtual credits were added.');
                setLoading(true);
                await loadWallet();
              } catch (requestError) {
                setError(getApiErrorMessage(requestError, 'Checkout was closed; payment status could not be refreshed.'));
              }
            }
            setSubmitting(false);
          },
        },
      });
      checkout.on('payment.failed', async () => {
        setError('Payment was not completed. No virtual credits were added.');
        try {
          await wallet.cancelPayment(userId, order.order_id);
          setLoading(true);
          await loadWallet();
        } catch (requestError) {
          setError(getApiErrorMessage(requestError, 'Payment failed; status could not be refreshed.'));
        } finally {
          setSubmitting(false);
        }
      });
      checkout.open();
      setAmount('');
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Unable to add virtual money.'));
      setSubmitting(false);
    }
  };

  const balance = readAmount(walletData, 'available_cash', 'balance', 'available_balance');
  const totalAdded = readAmount(walletData, 'total_added', 'total_virtual_money_added');
  const totalSpent = readAmount(walletData, 'total_spent', 'total_stock_spent');
  const portfolioValue = readAmount(walletData, 'portfolio_value', 'holdings_value');
  const totalProfitLoss = readAmount(walletData, 'total_profit_loss', 'total_pnl');

  return (
    <div className="space-y-6">
      <section>
        <p className="text-sm font-medium text-gold">Simulated currency · INR</p>
        <h2 className="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">Virtual wallet</h2>
        <p className="mt-2 text-sm text-muted">
          Credits are for simulated trading only: they do not represent real shares, cannot be withdrawn, and have no cash redemption value.
        </p>
      </section>

      {error && (
        <div role="alert" className="rounded-lg border border-negative/40 bg-negative/10 px-4 py-3 text-sm text-ink">
          {error}
        </div>
      )}
      {success && (
        <div role="status" className="rounded-lg border border-positive/40 bg-positive/10 px-4 py-3 text-sm text-ink">
          {success}
        </div>
      )}

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <WalletMetric label="Available cash" value={balance} loading={loading} highlight />
        <WalletMetric label="Virtual cash added" value={totalAdded} loading={loading} />
        <WalletMetric label="Spent on stocks" value={totalSpent} loading={loading} />
        <WalletMetric label="Portfolio value" value={portfolioValue} loading={loading} />
        <WalletMetric label="Profit / loss" value={totalProfitLoss} loading={loading} />
      </section>

      <section className="grid grid-cols-1 gap-6 xl:grid-cols-5">
        <div className="rounded-xl border border-line bg-panel p-5 shadow-panel xl:col-span-2">
          <div className="flex items-start gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-lg border border-gold/30 bg-gold/10 text-gold">
              <WalletIcon size={19} />
            </span>
            <div>
              <h3 className="font-semibold">Add virtual money</h3>
              <p className="mt-1 text-sm leading-5 text-muted">
                Secure checkout is in provider test mode pending merchant approval. No real payment is enabled here.
              </p>
            </div>
          </div>
          <form onSubmit={handleTopUp} className="mt-5 space-y-4">
            <div className="grid grid-cols-2 gap-2">
              {quickAmounts.map((quickAmount) => (
                <button
                  type="button"
                  key={quickAmount}
                  onClick={() => setAmount(String(quickAmount))}
                  className="rounded-lg border border-line bg-midnight px-3 py-2 text-sm text-muted transition hover:border-gold/60 hover:text-gold-light"
                >
                  {formatCurrency(quickAmount)}
                </button>
              ))}
            </div>
            <div>
              <label htmlFor="top-up-amount" className="mb-2 block text-sm font-medium text-muted">
                Custom amount (INR)
              </label>
              <input
                id="top-up-amount"
                type="number"
                min="1"
                max="100000"
                step="0.01"
                inputMode="decimal"
                value={amount}
                onChange={(event) => setAmount(event.target.value)}
                placeholder="Enter an amount"
                className="w-full rounded-lg border-line bg-midnight px-3 py-2.5 text-ink placeholder:text-muted/70 focus:border-gold focus:ring-gold"
                required
              />
            </div>
            <button
              type="submit"
              disabled={submitting || loading}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-gold px-4 py-2.5 text-sm font-semibold text-navy transition-colors hover:bg-gold-light disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Plus size={17} />
              {submitting ? 'Opening secure checkout…' : 'Continue to payment'}
            </button>
          </form>
        </div>

        <div className="overflow-hidden rounded-xl border border-line bg-panel shadow-panel xl:col-span-3">
          <div className="border-b border-line px-5 py-4">
            <h3 className="font-semibold">Wallet transactions</h3>
            <p className="mt-1 text-sm text-muted">Starting grant, top-ups, and trade cash flow.</p>
          </div>
          {loading ? (
            <div className="p-8 text-center text-sm text-muted">Loading transactions…</div>
          ) : transactions.length ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[560px] text-left text-sm">
                <thead className="bg-midnight text-xs uppercase tracking-wide text-muted">
                  <tr>
                    <th className="px-5 py-3 font-medium">Transaction</th>
                    <th className="px-5 py-3 font-medium">Details</th>
                    <th className="px-5 py-3 text-right font-medium">Amount</th>
                    <th className="px-5 py-3 text-right font-medium">Date</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {transactions.map((transaction) => {
                    const transactionAmount = Number(transaction.amount || 0);
                    const incoming = transactionAmount >= 0;
                    return (
                      <tr key={transaction.id} className="transition-colors hover:bg-midnight/60">
                        <td className="px-5 py-4">
                          <span className={`inline-flex items-center gap-2 capitalize ${incoming ? 'text-positive' : 'text-muted'}`}>
                            {incoming ? <ArrowDownLeft size={16} /> : <ArrowUpRight size={16} />}
                            {(transaction.transaction_type || transaction.type || 'transaction').replaceAll('_', ' ')}
                          </span>
                        </td>
                        <td className="px-5 py-4 text-muted">
                          {transaction.symbol
                            ? `${transaction.symbol} · ${transaction.quantity || 0} shares`
                            : 'Virtual wallet'}
                        </td>
                        <td className={`px-5 py-4 text-right font-medium ${incoming ? 'text-positive' : 'text-ink'}`}>
                          {incoming ? '+' : '−'}{formatCurrency(Math.abs(transactionAmount))}
                        </td>
                        <td className="whitespace-nowrap px-5 py-4 text-right text-muted">
                          {transaction.timestamp ? new Date(transaction.timestamp).toLocaleDateString('en-IN') : '—'}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="p-10 text-center text-sm text-muted">
              No wallet transactions are available.
            </div>
          )}
        </div>
      </section>

      <section className="overflow-hidden rounded-xl border border-line bg-panel shadow-panel">
        <div className="border-b border-line px-5 py-4">
          <h3 className="font-semibold">Payment history</h3>
          <p className="mt-1 text-sm text-muted">Payment records are separate from stock trades.</p>
        </div>
        {loading ? (
          <div className="p-8 text-center text-sm text-muted">Loading payment records…</div>
        ) : payments.length ? (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[600px] text-left text-sm">
              <thead className="bg-midnight text-xs uppercase tracking-wide text-muted">
                <tr>
                  <th className="px-5 py-3 font-medium">Payment</th>
                  <th className="px-5 py-3 font-medium">Gateway reference</th>
                  <th className="px-5 py-3 text-right font-medium">Amount</th>
                  <th className="px-5 py-3 text-right font-medium">Status</th>
                  <th className="px-5 py-3 text-right font-medium">Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {payments.map((payment) => (
                  <tr key={payment.id}>
                    <td className="px-5 py-4 font-medium">#{payment.id}</td>
                    <td className="px-5 py-4 text-muted">{payment.payment_id || payment.order_id || '—'}</td>
                    <td className="px-5 py-4 text-right">{formatCurrency(Number(payment.amount || 0))}</td>
                    <td className="px-5 py-4 text-right capitalize">{payment.status.replaceAll('_', ' ')}</td>
                    <td className="whitespace-nowrap px-5 py-4 text-right text-muted">
                      {payment.created_at ? new Date(payment.created_at).toLocaleString('en-IN') : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="p-8 text-center text-sm text-muted">No payment records yet.</div>
        )}
      </section>
    </div>
  );
};

const WalletMetric = ({ label, value, loading, highlight = false }) => (
  <div className="rounded-xl border border-line bg-panel p-4 shadow-panel">
    <p className="text-xs text-muted">{label}</p>
    <p className={`mt-3 text-xl font-semibold ${highlight ? 'text-gold-light' : 'text-ink'}`}>
      {loading ? 'Loading…' : value === null ? '—' : formatCurrency(value)}
    </p>
  </div>
);

export default Wallet;
