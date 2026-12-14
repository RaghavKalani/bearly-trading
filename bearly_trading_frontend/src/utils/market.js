const marketTimeFormatter = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata',
  dateStyle: 'medium',
  timeStyle: 'medium',
});

export const formatMarketTimestamp = (value) => {
  if (!value) return 'Waiting for first cycle';
  const timestamp = new Date(value);
  return Number.isNaN(timestamp.getTime())
    ? 'Timestamp unavailable'
    : marketTimeFormatter.format(timestamp);
};

export const formatEventName = (eventType = '') =>
  eventType.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());
