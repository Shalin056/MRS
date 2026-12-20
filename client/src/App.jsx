// The whole website: the top bar with its tabs, the current screen, the
// details pop-up and the footer. Which screen shows comes from the page
// address (see lib/address.js).
import { useEffect, useState } from 'react';
import { api } from './api/client.js';
import { MovieDetails } from './components/MovieDetails.jsx';
import { arrowKeyHandler } from './hooks/useArrowKeys.js';
import { usePageAddress } from './lib/address.js';
import { usePosterColour } from './lib/posterColour.js';
import { MemoirProvider, useMemoir } from './memoir/MemoirContext.jsx';
import { MemoirView } from './views/MemoirView.jsx';
import { PopularView } from './views/PopularView.jsx';
import { SimilarView } from './views/SimilarView.jsx';

const TABS = [
  { id: 'discover', label: 'Discover' },
  { id: 'memoir', label: 'My memoir' },
  { id: 'popular', label: 'Top rated' },
];
const SITE_NAME = 'Memoirly';

/**
 * Sets the two CSS variables the black-and-white theme is built on:
 * --memoir (0 to 1): how much colour the whole site has, from the memoir size;
 * --accent: the main colour of the movie in focus (the picked one, else the
 *   latest one added to the memoir). Without one the accent stays silver.
 */
function useNoirTheme(focusPoster) {
  const { items, level } = useMemoir();
  const latestWithPoster = [...items].reverse().find((movie) => movie.poster_url);
  const focusColour = usePosterColour(focusPoster);
  const memoirColour = usePosterColour(latestWithPoster?.poster_url);
  const accent = focusColour ?? memoirColour;

  useEffect(() => {
    const style = document.documentElement.style;
    style.setProperty('--memoir', String(level));
    if (accent) style.setProperty('--accent', accent);
    else style.removeProperty('--accent');
  }, [level, accent]);
}

/** Only the fields a movie needs to be shown at the top of Discover. */
function shortMovie(movie) {
  return { tmdb_id: movie.tmdb_id, title: movie.title, release_year: movie.release_year, poster_url: movie.poster_url };
}

/**
 * The movie the address points to (e.g. /movie/155). When we arrive by a
 * shared link or a refresh, we only know its id, so its title and poster are
 * loaded. A movie that doesn't exist sends the visitor back to the start.
 */
function usePickedMovie(movieId, goHome, setMessage) {
  const [movie, setMovie] = useState(null);

  useEffect(() => {
    if (!movieId) return undefined;
    if (movie?.tmdb_id === movieId) return undefined; // already known
    const controller = new AbortController();
    api
      .movie(movieId, { signal: controller.signal })
      .then((found) => setMovie(shortMovie(found)))
      .catch((error) => {
        if (error.name === 'AbortError') return;
        setMessage(error.message);
        // Only leave the page if the movie really doesn't exist; for other
        // problems (e.g. the server is busy) a refresh may work, so stay.
        if (error.code === 'MOVIE_NOT_FOUND') goHome();
      });
    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [movieId]);

  // Only return the movie if it is the one the address asks for.
  return [movie?.tmdb_id === movieId ? movie : null, setMovie];
}

function Site() {
  const memoir = useMemoir();
  const { page, goTo } = usePageAddress();
  const [detailsId, setDetailsId] = useState(null);
  const goHome = () => goTo({ tab: 'discover' });
  const backToStart = () => goTo({ tab: 'discover' }, { replace: true });
  const [movie, setMovie] = usePickedMovie(page.movieId, backToStart, memoir.setMessage);

  useNoirTheme(page.tab === 'discover' ? movie?.poster_url : null);

  // The browser tab's title, e.g. "Movies like Up · Memoirly".
  useEffect(() => {
    const titles = { memoir: 'My memoir', popular: 'Top rated' };
    let title = titles[page.tab];
    if (page.tab === 'discover' && movie) title = `Movies like ${movie.title}`;
    document.title = title ? `${title} · ${SITE_NAME}` : `${SITE_NAME} · Your taste, remembered`;
  }, [page.tab, movie]);

  // "More like this" from anywhere jumps to Discover for that movie.
  const findSimilar = (picked) => {
    setMovie(shortMovie(picked)); // we already have its details: no need to load them
    setDetailsId(null);
    goTo({ tab: 'discover', movieId: picked.tmdb_id, strategy: page.strategy });
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };
  // Switching the kind of suggestions doesn't add a Back step.
  const changeStrategy = (strategy) => goTo({ ...page, strategy }, { replace: true });
  const changeTab = (tab) => goTo({ tab });
  const showDetails = (picked) => setDetailsId(picked.tmdb_id);

  return (
    <>
      <header className="topbar">
        <div className="topbar__inner">
          <button type="button" className="brand" onClick={goHome} aria-label="Memoirly, back to the start">
            <span className="brand__mark" aria-hidden="true">M</span>
            <span>Memoir<em>ly</em></span>
          </button>
          <nav
            className="tabs"
            role="tablist"
            aria-label="Ways to find movies"
            onKeyDown={arrowKeyHandler(TABS.map((tab) => tab.id), page.tab, changeTab)}
          >
            {TABS.map((tab) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                data-id={tab.id}
                aria-selected={page.tab === tab.id}
                tabIndex={page.tab === tab.id ? 0 : -1}
                className={page.tab === tab.id ? 'is-active' : ''}
                onClick={() => changeTab(tab.id)}
              >
                {tab.label}
                {tab.id === 'memoir' && memoir.items.length > 0 && (
                  <span className="tabs__count" aria-hidden="true">{memoir.items.length}</span>
                )}
              </button>
            ))}
          </nav>
        </div>
      </header>

      <main className="page">
        {page.tab === 'discover' && (
          <SimilarView
            movie={movie}
            strategy={page.strategy}
            onSelectMovie={findSimilar}
            onStrategy={changeStrategy}
            onShowDetails={showDetails}
          />
        )}
        {page.tab === 'memoir' && <MemoirView onShowDetails={showDetails} onSelectMovie={findSimilar} />}
        {page.tab === 'popular' && <PopularView onShowDetails={showDetails} onSelectMovie={findSimilar} />}
      </main>

      {memoir.message && (
        <p className="toast" role="status">
          {memoir.message}
        </p>
      )}

      {detailsId !== null && (
        <MovieDetails movieId={detailsId} onClose={() => setDetailsId(null)} onFindSimilar={findSimilar} />
      )}

      <footer className="credits">
        <p className="credits__end">Fin.</p>
        <p>
          Movie information and posters from <a href="https://www.themoviedb.org/" target="_blank" rel="noreferrer">TMDB</a> ·
          fan ratings from <a href="https://grouplens.org/datasets/movielens/" target="_blank" rel="noreferrer">MovieLens</a>
        </p>
        <p>This product uses the TMDB API but is not endorsed or certified by TMDB.</p>
      </footer>
    </>
  );
}

export default function App() {
  return (
    <MemoirProvider>
      <Site />
    </MemoirProvider>
  );
}
