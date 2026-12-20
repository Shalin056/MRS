import { api } from '../api/client.js';
import { ResultsSection } from '../components/ResultsSection.jsx';
import { SearchBox } from '../components/SearchBox.jsx';
import { Empty } from '../components/Status.jsx';

export const STRATEGIES = [
  { id: 'content', label: 'Content-based', help: 'Similar story, genres, keywords, cast and director.' },
  { id: 'collaborative', label: 'Collaborative', help: 'Movies the same MovieLens users rated alike.' },
  { id: 'hybrid', label: 'Hybrid', help: 'A blend of both scores.' },
];

export function SimilarView({ movie, strategy, onSelectMovie, onStrategy, onShowDetails }) {
  const current = STRATEGIES.find((s) => s.id === strategy);

  return (
    <>
      <SearchBox onSelect={onSelectMovie} />

      <div className="segmented" role="radiogroup" aria-label="Recommendation method">
        {STRATEGIES.map((s) => (
          <button
            key={s.id}
            type="button"
            role="radio"
            aria-checked={s.id === strategy}
            className={s.id === strategy ? 'is-active' : ''}
            onClick={() => onStrategy(s.id)}
          >
            {s.label}
          </button>
        ))}
      </div>
      <p className="hint">{current.help}</p>

      {movie ? (
        <ResultsSection
          key={`${strategy}-${movie.tmdb_id}`}
          title={`Because you picked ${movie.title}`}
          load={(page, signal) => api.similar(strategy, movie.tmdb_id, page, { signal })}
          notice={(data) =>
            data?.fallback === 'content' && (
              <p className="notice">Not enough user ratings for this movie yet, so these are content-based.</p>
            )
          }
          onShowDetails={onShowDetails}
          onFindSimilar={onSelectMovie}
        />
      ) : (
        <Empty>Search for a movie you like to get recommendations.</Empty>
      )}
    </>
  );
}
