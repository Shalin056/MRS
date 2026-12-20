import { useEffect, useState } from 'react';
import { MovieDetails } from './components/MovieDetails.jsx';
import { arrowKeyHandler } from './hooks/useArrowKeys.js';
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

/**
 * Sets the two CSS variables the noir theme is built on:
 * --memoir (0..1): how much colour the whole site has, from the memoir size;
 * --accent: the main colour of the movie in focus (the picked one, else the
 *   latest one added to the memoir). Without one the accent stays silver.
 */
function useNoirTheme(focusPoster) {
  const { items, level } = useMemoir();
  const latest = [...items].reverse().find((m) => m.poster_url);
  const focus = usePosterColour(focusPoster);
  const remembered = usePosterColour(latest?.poster_url);
  const accent = focus ?? remembered;

  useEffect(() => {
    const root = document.documentElement.style;
    root.setProperty('--memoir', String(level));
    if (accent) root.setProperty('--accent', accent);
    else root.removeProperty('--accent');
  }, [level, accent]);
}

function Site() {
  const memoir = useMemoir();
  const [tab, setTab] = useState('discover');
  const [movie, setMovie] = useState(null);
  const [strategy, setStrategy] = useState('hybrid');
  const [detailsId, setDetailsId] = useState(null);

  useNoirTheme(tab === 'discover' ? movie?.poster_url : null);

  // "More like this" from anywhere jumps to Discover for that movie.
  const findSimilar = (m) => {
    setMovie({ tmdb_id: m.tmdb_id, title: m.title, release_year: m.release_year, poster_url: m.poster_url });
    setDetailsId(null);
    setTab('discover');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };
  const showDetails = (m) => setDetailsId(m.tmdb_id);
  const goHome = () => {
    setMovie(null);
    setTab('discover');
  };

  return (
    <>
      <header className="topbar">
        <div className="topbar__inner">
          <button type="button" className="brand" onClick={goHome} aria-label="Memoirly, back to the start">
            <span className="brand__mark" aria-hidden="true">M</span>
            <span>Memoir<em>ly</em></span>
          </button>
          <nav className="tabs" role="tablist" aria-label="Ways to find movies" onKeyDown={arrowKeyHandler(TABS.map((t) => t.id), tab, setTab)}>
            {TABS.map((t) => (
              <button
                key={t.id}
                type="button"
                role="tab"
                data-id={t.id}
                aria-selected={tab === t.id}
                tabIndex={tab === t.id ? 0 : -1}
                className={tab === t.id ? 'is-active' : ''}
                onClick={() => setTab(t.id)}
              >
                {t.label}
                {t.id === 'memoir' && memoir.items.length > 0 && (
                  <span className="tabs__count" aria-hidden="true">{memoir.items.length}</span>
                )}
              </button>
            ))}
          </nav>
        </div>
      </header>

      <main className="page">
        {tab === 'discover' && (
          <SimilarView movie={movie} strategy={strategy} onSelectMovie={findSimilar} onStrategy={setStrategy} onShowDetails={showDetails} />
        )}
        {tab === 'memoir' && <MemoirView onShowDetails={showDetails} onSelectMovie={findSimilar} />}
        {tab === 'popular' && <PopularView onShowDetails={showDetails} onSelectMovie={findSimilar} />}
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
