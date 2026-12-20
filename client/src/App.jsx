import { useState } from 'react';
import { MovieDetails } from './components/MovieDetails.jsx';
import { arrowKeyHandler } from './hooks/useArrowKeys.js';
import { FavouritesView } from './views/FavouritesView.jsx';
import { PopularView } from './views/PopularView.jsx';
import { SimilarView } from './views/SimilarView.jsx';

const TABS = [
  { id: 'movie', label: 'Find similar movies' },
  { id: 'favourites', label: 'Picks for you' },
  { id: 'popular', label: 'Top rated' },
];

export default function App() {
  const [tab, setTab] = useState('movie');
  const [movie, setMovie] = useState(null);
  const [strategy, setStrategy] = useState('hybrid');
  const [detailsId, setDetailsId] = useState(null);

  // "More like this" from anywhere jumps to the first tab for that movie.
  const findSimilar = (m) => {
    setMovie({ tmdb_id: m.tmdb_id, title: m.title });
    setDetailsId(null);
    setTab('movie');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };
  const showDetails = (m) => setDetailsId(m.tmdb_id);
  const goHome = () => {
    setMovie(null);
    setTab('movie');
  };

  return (
    <main className="home">
      <h1>
        <button type="button" className="home__title" onClick={goHome}>Movie Recommendation System</button>
      </h1>
      <p className="tagline">Find your next favourite movie.</p>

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
          </button>
        ))}
      </nav>

      {tab === 'movie' && (
        <SimilarView movie={movie} strategy={strategy} onSelectMovie={findSimilar} onStrategy={setStrategy} onShowDetails={showDetails} />
      )}
      {tab === 'favourites' && <FavouritesView onShowDetails={showDetails} onSelectMovie={findSimilar} />}
      {tab === 'popular' && <PopularView onShowDetails={showDetails} onSelectMovie={findSimilar} />}

      {detailsId !== null && (
        <MovieDetails movieId={detailsId} onClose={() => setDetailsId(null)} onFindSimilar={findSimilar} />
      )}

      <footer className="footer">
        Movie information and posters from <a href="https://www.themoviedb.org/" target="_blank" rel="noreferrer">TMDB</a> ·
        fan ratings from <a href="https://grouplens.org/datasets/movielens/" target="_blank" rel="noreferrer">MovieLens</a>
      </footer>
    </main>
  );
}
