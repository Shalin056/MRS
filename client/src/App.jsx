import { useState } from 'react';
import { MovieDetails } from './components/MovieDetails.jsx';
import { PopularView } from './views/PopularView.jsx';
import { SimilarView } from './views/SimilarView.jsx';
import { UserView } from './views/UserView.jsx';

const TABS = [
  { id: 'movie', label: 'By movie' },
  { id: 'user', label: 'For a user' },
  { id: 'popular', label: 'Popular' },
];

export default function App() {
  const [tab, setTab] = useState('movie');
  const [movie, setMovie] = useState(null);
  const [strategy, setStrategy] = useState('content');
  const [detailsId, setDetailsId] = useState(null);

  // "More like this" from anywhere jumps to the By-movie tab for that movie.
  const findSimilar = (m) => {
    setMovie({ tmdb_id: m.tmdb_id, title: m.title });
    setDetailsId(null);
    setTab('movie');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };
  const showDetails = (m) => setDetailsId(m.tmdb_id);

  return (
    <main className="home">
      <h1>Movie Recommendation System</h1>

      <nav className="tabs" role="tablist" aria-label="Ways to get recommendations">
        {TABS.map((t) => (
          <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} className={tab === t.id ? 'is-active' : ''} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </nav>

      {tab === 'movie' && (
        <SimilarView movie={movie} strategy={strategy} onSelectMovie={findSimilar} onStrategy={setStrategy} onShowDetails={showDetails} />
      )}
      {tab === 'user' && <UserView onShowDetails={showDetails} onSelectMovie={findSimilar} />}
      {tab === 'popular' && <PopularView onShowDetails={showDetails} onSelectMovie={findSimilar} />}

      {detailsId !== null && (
        <MovieDetails movieId={detailsId} onClose={() => setDetailsId(null)} onFindSimilar={findSimilar} />
      )}

      <footer className="footer">
        Movie data from <a href="https://www.themoviedb.org/" target="_blank" rel="noreferrer">TMDB</a> · ratings from{' '}
        <a href="https://grouplens.org/datasets/movielens/" target="_blank" rel="noreferrer">MovieLens</a>
      </footer>
    </main>
  );
}
