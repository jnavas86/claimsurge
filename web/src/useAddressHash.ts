import { useEffect, useState } from 'react';

/** What follows the # in the address, such as an open case, so the back button returns to where you were. */
export function useAddressHash() {
  const [hash, setHash] = useState(() => window.location.hash.slice(1));
  useEffect(() => {
    const changed = () => setHash(window.location.hash.slice(1));
    window.addEventListener('hashchange', changed);
    return () => window.removeEventListener('hashchange', changed);
  }, []);
  return hash;
}
