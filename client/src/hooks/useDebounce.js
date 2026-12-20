import { useEffect, useState } from 'react';

/**
 * Wait until `value` has stopped changing for `delayMs`, then return it.
 * The search box uses it so we search once the visitor pauses typing,
 * not after every single key.
 */
export function useDebounce(value, delayMs = 250) {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(timer);
  }, [value, delayMs]);
  return debounced;
}
