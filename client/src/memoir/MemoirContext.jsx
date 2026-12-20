// "Your memoir" is the list of movies a visitor loved.
//
// - Every screen can read it and add to it (that is what a React "context" is
//   for: sharing one piece of data with every component).
// - It is saved in the browser (localStorage), so it is still there next time.
// - It decides how much colour the site has: an empty memoir means pure black
//   and white, and each movie added brings some colour back.
import { createContext, useContext, useEffect, useState } from 'react';

export const MAX_MEMOIR = 10; // the most movies a memoir can hold
export const FULL_COLOUR_AT = 5; // with this many movies the site is in full colour

// The name the memoir is saved under in the browser. It still says "mrs"
// (the project's old name) so that lists saved before the rename still load.
export const STORAGE_KEY = 'mrs:favourites';

/** True if `movie` looks like a real saved movie (has a positive id and a title). */
function isValidMovie(movie) {
  if (!movie) return false;
  const hasGoodId = Number.isInteger(movie.tmdb_id) && movie.tmdb_id > 0;
  const hasTitle = typeof movie.title === 'string' && movie.title.trim() !== '';
  return hasGoodId && hasTitle;
}

/**
 * Read the saved memoir from the browser.
 * Anything broken (not a list, bad entries, duplicates, too many) is skipped,
 * so a damaged save can never crash the site.
 */
export function loadSaved(storage = globalThis.localStorage) {
  let saved;
  try {
    saved = JSON.parse(storage.getItem(STORAGE_KEY));
  } catch {
    return []; // the saved text isn't valid JSON
  }
  if (!Array.isArray(saved)) return [];

  const movies = [];
  const idsSeen = new Set();
  for (const movie of saved) {
    if (!isValidMovie(movie)) continue;
    if (idsSeen.has(movie.tmdb_id)) continue; // skip duplicates
    idsSeen.add(movie.tmdb_id);
    movies.push(movie);
  }
  return movies.slice(0, MAX_MEMOIR);
}

/** Keep only the details we need to show a memoir movie (and colour the site). */
function memoirEntry(movie) {
  const entry = { tmdb_id: movie.tmdb_id, title: movie.title };
  if (movie.release_year) entry.release_year = movie.release_year;
  if (movie.poster_url) entry.poster_url = movie.poster_url;
  return entry;
}

const MemoirContext = createContext(null);

/** Wrap the whole app in this so every screen can use the memoir. */
export function MemoirProvider({ children }) {
  const [movies, setMovies] = useState(() => loadSaved());
  // A short message for the visitor, e.g. "Toy Story is already in your memoir."
  const [message, setMessage] = useState('');

  // Save the memoir in the browser every time it changes.
  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(movies));
    } catch {
      // Private browsing or a full disk: the memoir just won't be remembered.
    }
  }, [movies]);

  // Hide the message after 5 seconds.
  useEffect(() => {
    if (!message) return undefined;
    const timer = setTimeout(() => setMessage(''), 5000);
    return () => clearTimeout(timer);
  }, [message]);

  function has(tmdbId) {
    return movies.some((movie) => movie.tmdb_id === tmdbId);
  }

  /** Add a movie. Returns true if it was added. */
  function add(movie) {
    if (has(movie.tmdb_id)) {
      setMessage(`${movie.title} is already in your memoir.`);
      return false;
    }
    if (movies.length >= MAX_MEMOIR) {
      setMessage(`Your memoir holds up to ${MAX_MEMOIR} movies. Remove one to add another.`);
      return false;
    }
    setMessage('');
    setMovies([...movies, memoirEntry(movie)]);
    return true;
  }

  function remove(tmdbId) {
    setMessage('');
    setMovies(movies.filter((movie) => movie.tmdb_id !== tmdbId));
  }

  /** Add the movie if it isn't in the memoir yet, otherwise remove it (the ♡ button). */
  function toggle(movie) {
    if (has(movie.tmdb_id)) remove(movie.tmdb_id);
    else add(movie);
  }

  /** Replace the whole memoir, e.g. with the example list, or [] to start over. */
  function replaceAll(newMovies) {
    setMessage('');
    setMovies(newMovies.map(memoirEntry));
  }

  /** Remove several movies at once (ones that no longer exist in the data). */
  function removeMany(tmdbIds) {
    setMovies((current) => current.filter((movie) => !tmdbIds.includes(movie.tmdb_id)));
  }

  // Everything the screens can use.
  const memoir = {
    items: movies,
    has,
    add,
    remove,
    toggle,
    replace: replaceAll,
    removeIds: removeMany,
    full: movies.length >= MAX_MEMOIR,
    // How much colour the site has: 0 = black and white, 1 = full colour.
    level: Math.min(1, movies.length / FULL_COLOUR_AT),
    message,
    setMessage,
  };

  return <MemoirContext.Provider value={memoir}>{children}</MemoirContext.Provider>;
}

/** Use this inside any component to read or change the memoir. */
export function useMemoir() {
  const memoir = useContext(MemoirContext);
  if (!memoir) throw new Error('useMemoir must be used inside <MemoirProvider>');
  return memoir;
}
