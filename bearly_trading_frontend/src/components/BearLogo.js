import React from 'react';

const BearLogo = ({ className = "w-16 h-16" }) => {
  return <img src="/logo.png" alt="Bearly Trading" className={`object-contain ${className}`} />;
};

export default BearLogo;
