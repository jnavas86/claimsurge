export const money = (amount: number) =>
  amount.toLocaleString('en-US', { style: 'currency', currency: 'USD', minimumFractionDigits: 0 });

export const day = (date: string) =>
  new Date(`${date}T00:00`).toLocaleDateString('en-US', { month: 'short', day: 'numeric' });

// The time and its AM or PM stay on one line.
export const moment = (time: string) =>
  new Date(time)
    .toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
    .replace(/\s(?=[AP]M$)/, '\u00a0');

export const capitalized = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
