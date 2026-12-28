export const money = (amount: number) =>
  amount.toLocaleString('en-US', { style: 'currency', currency: 'USD', minimumFractionDigits: 0 });

export const day = (date: string) =>
  new Date(`${date}T00:00`).toLocaleDateString('en-US', { month: 'short', day: 'numeric' });

/** The day in Florida at a moment, as the app's own words say it. */
export const floridaDay = (time: string) =>
  new Date(time).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'America/New_York' });

// The time and its AM or PM stay on one line.
export const moment = (time: string) =>
  new Date(time)
    .toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
    .replace(/\s(?=[AP]M$)/, '\u00a0');

/** As on a phone: the time alone for today's messages, the day and time for older ones. */
export const messageTime = (time: string) =>
  new Date(time).toDateString() === new Date().toDateString()
    ? new Date(time).toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })
    : moment(time);

export const capitalized = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

export const initials = (name: string) => name.split(' ').map((part) => part[0]).join('');
