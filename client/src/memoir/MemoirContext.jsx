// "Your memoir": the movies a visitor loved. It is shared by every screen
// (any movie card can be added to it), remembered in this browser only, and
// drives the colour of the whole site: with an empty memoir the site is pure
// black and white; each movie added brings a little colour back, fully at
// FULL_COLOUR_AT movies.
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';

export const MAX_MEMOIR = 10;
export const FULL_COLOUR_AT = 5;
// Key kept from before the Memoirly rename, so visitors keep their saved lists.
export const STORAGE_KEY = 'mrs:favourites';

const isValid = (m) =>
  m && Number.isInteger(m.tmdb_id) && m.tmdb_id > 0 && typeof m.title === 'string' && m.title.trim() !== '';

/** The saved list, ignoring anything broken (edited by hand, old format...). */
export function loadSaved(storage = globalThis.localStorage) {
  try {
    const saved = JSON.parse(storage.getItem(STORAGE_KEY));
    if (!Array.isArray(saved)) return [];
    const seen = new Set();
    return saved
      .filter((m) => isValid(m) && !seen.has(m.tmdb_id) && seen.add(m.tmdb_id))
      .slice(0, MAX_MEMOIR);
  } catch {
    return [];
  }
}

// Only what is needed to show and colour a memoir entry.
const entry = ({ tmdb_id, title, release_year, poster_url }) =>
  Object.fromEntries(Object.entries({ tmdb_id, title, release_year, poster_url }).filter(([, v]) => v != null));

const MemoirContext = createContext(null);

export function MemoirProvider({ children }) {
  const [items, setItems] = useState(() => loadSaved());
  const [message, setMessage] = useState('');

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
    } catch {
      /* private mode or storage full: the memoir just won't be remembered */
    }
  }, [items]);

  // Short messages ("already in your memoir") fade after a few seconds.
  useEffect(() => {
    if (!message) return undefined;
    const timer = setTimeout(() => setMessage(''), 5000);
    return () => clearTimeout(timer);
  }, [message]);

  const has = useCallback((id) => items.some((m) => m.tmdb_id === id), [items]);

  const add = useCallback(
    (movie) => {
      if (items.some((m) => m.tmdb_id === movie.tmdb_id)) {
        setMessage(`${movie.title} is already in your memoir.`);
        return false;
      }
      if (items.length >= MAX_MEMOIR) {
        setMessage(`Your memoir holds up to ${MAX_MEMOIR} movies. Remove one to add another.`);
        return false;
      }
      setMessage('');
      setItems((list) => [...list, entry(movie)]);
      return true;
    },
    [items],
  );

  const value = useMemo(
    () => ({
      items,
      has,
      add,
      remove: (id) => {
        setMessage('');
        setItems((list) => list.filter((m) => m.tmdb_id !== id));
      },
      toggle: (movie) => (items.some((m) => m.tmdb_id === movie.tmdb_id)
        ? setItems((list) => list.filter((m) => m.tmdb_id !== movie.tmdb_id))
        : add(movie)),
      replace: (list) => {
        setMessage('');
        setItems(list.map(entry));
      },
      removeIds: (ids) => setItems((list) => list.filter((m) => !ids.includes(m.tmdb_id))),
      full: items.length >= MAX_MEMOIR,
      level: Math.min(1, items.length / FULL_COLOUR_AT),
      message,
      setMessage,
    }),
    [items, has, add, message],
  );

  return <MemoirContext.Provider value={value}>{children}</MemoirContext.Provider>;
}

export function useMemoir() {
  const memoir = useContext(MemoirContext);
  if (!memoir) throw new Error('useMemoir must be used inside <MemoirProvider>');
  return memoir;
}
