import React from 'react';
import { Coins } from 'lucide-react';
import { formatCoins } from '../utils/currency';

const CoinAmount = ({ value, className = '', iconSize = 15 }) => (
  <span className={`inline-flex items-center gap-1 ${className}`}>
    <Coins size={iconSize} aria-hidden="true" className="shrink-0 text-gold" />
    <span>{formatCoins(value)}</span>
  </span>
);

export default CoinAmount;
