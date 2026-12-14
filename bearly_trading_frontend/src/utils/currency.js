const numberFormatter = new Intl.NumberFormat('en-IN', {
  maximumFractionDigits: 2,
});

export const formatCoins = (value) => {
  if (value === null || value === undefined || value === '') return '— Coins';
  const amount = Number(value);
  return Number.isFinite(amount) ? `${numberFormatter.format(amount)} Coins` : '— Coins';
};

export const formatCoinNumber = (value) => {
  if (value === null || value === undefined || value === '') return '—';
  const amount = Number(value);
  return Number.isFinite(amount) ? numberFormatter.format(amount) : '—';
};

export const formatINR = (value) => {
  if (value === null || value === undefined || value === '') return '—';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format(Number(value));
};
