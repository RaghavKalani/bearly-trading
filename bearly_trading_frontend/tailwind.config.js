/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./public/index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: '#101C32',
        midnight: '#182943',
        panel: '#1D304B',
        gold: '#C9A451',
        'gold-light': '#E0BD70',
        ink: '#F5F5F5',
        muted: '#AAB6C8',
        line: '#31435A',
        positive: '#65B88A',
        negative: '#D87979',
        'dark-950': '#101C32',
      },
      boxShadow: {
        panel: '0 12px 32px rgba(4, 12, 24, 0.18)',
      },
    },
  },
  plugins: [require('@tailwindcss/forms')],
};
