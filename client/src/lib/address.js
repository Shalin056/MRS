// Page addresses (URLs), so Back, Forward, refresh and sharing a link all work.
//
//   /                          Discover, nothing picked yet
//   /movie/155                 Discover, showing movies like The Dark Knight (id 155)
//   /movie/155?show=story      ...with "Similar story & cast" selected
//   /memoir                    My memoir
//   /top-rated                 Top rated
//
// The address is the single source of truth: clicking a tab changes the
// address, and the page shows whatever the address says.
import { useEffect, useState } from 'react';

// Words used in the address for each kind of suggestion, and the API's names for them.
const SHOW_WORDS = { best: 'hybrid', story: 'content', fans: 'collaborative' };
const DEFAULT_STRATEGY = 'hybrid';

/** Turn an address into what the page should show: { tab, movieId, strategy }. */
export function readAddress(path, search = '') {
  const page = { tab: 'discover', movieId: null, strategy: DEFAULT_STRATEGY };

  if (path === '/memoir') return { ...page, tab: 'memoir' };
  if (path === '/top-rated') return { ...page, tab: 'popular' };

  const movieMatch = path.match(/^\/movie\/(\d{1,10})\/?$/); // e.g. /movie/155
  if (movieMatch) {
    const show = new URLSearchParams(search).get('show');
    page.movieId = Number(movieMatch[1]);
    page.strategy = SHOW_WORDS[show] ?? DEFAULT_STRATEGY;
  }
  return page; // anything unknown shows the Discover start page
}

/** The opposite of readAddress: the address for { tab, movieId, strategy }. */
export function addressFor({ tab, movieId = null, strategy = DEFAULT_STRATEGY }) {
  if (tab === 'memoir') return '/memoir';
  if (tab === 'popular') return '/top-rated';
  if (!movieId) return '/';
  if (strategy === DEFAULT_STRATEGY) return `/movie/${movieId}`;
  const word = Object.keys(SHOW_WORDS).find((key) => SHOW_WORDS[key] === strategy);
  return `/movie/${movieId}?show=${word}`;
}

function currentPage() {
  return readAddress(window.location.pathname, window.location.search);
}

/**
 * React hook: `{ page, goTo }`. `page` is what the address points to, and
 * `goTo(newPage, { replace })` moves to another one. `replace: true` changes the address without adding
 * a Back step (used for small changes, like switching the kind of suggestions).
 */
export function usePageAddress() {
  const [page, setPage] = useState(currentPage);

  // The browser's Back and Forward buttons fire "popstate".
  useEffect(() => {
    const onBackOrForward = () => setPage(currentPage());
    window.addEventListener('popstate', onBackOrForward);
    return () => window.removeEventListener('popstate', onBackOrForward);
  }, []);

  function goTo(newPage, { replace = false } = {}) {
    const address = addressFor(newPage);
    if (address !== window.location.pathname + window.location.search) {
      if (replace) window.history.replaceState(null, '', address);
      else window.history.pushState(null, '', address);
    }
    setPage(readAddress(window.location.pathname, window.location.search));
  }

  return { page, goTo };
}
