import { useMemoir } from '../memoir/MemoirContext.jsx';

export function Poster({ movie, className = 'poster' }) {
  return movie.poster_url ? (
    <img className={className} src={movie.poster_url} alt={`${movie.title} poster`} loading="lazy" />
  ) : (
    // The title is drawn by CSS (data-title), so it isn't read or found twice.
    <div className={`${className} poster--empty`} aria-hidden="true" data-title={movie.title} />
  );
}

/** Heart button that adds a movie to (or removes it from) the visitor's memoir. */
export function MemoirButton({ movie, withText = false }) {
  const memoir = useMemoir();
  const kept = memoir.has(movie.tmdb_id);
  const label = kept ? `Remove ${movie.title} from your memoir` : `Add ${movie.title} to your memoir`;
  return (
    <button
      type="button"
      className={`memoir-btn${kept ? ' is-kept' : ''}${withText ? ' memoir-btn--text' : ''}`}
      onClick={() => memoir.toggle(movie)}
      aria-label={withText ? undefined : label}
      title={label}
    >
      <span aria-hidden="true">{kept ? '♥' : '♡'}</span>
      {withText && (kept ? ' In your memoir' : ' Add to my memoir')}
    </button>
  );
}

/**
 * One movie. Posters are black and white like an old film; a card turns to
 * full colour when it is `vivid` (a suggestion for the visitor's pick) or the
 * movie is in their memoir.
 */
export function MovieCard({ movie, onShowDetails, onFindSimilar, vivid = false }) {
  const memoir = useMemoir();
  const kept = memoir.has(movie.tmdb_id);
  const meta = [
    movie.release_year,
    movie.vote_average > 0 && `★ ${movie.vote_average.toFixed(1)}`,
  ].filter(Boolean);

  return (
    <li className={`card${vivid || kept ? ' is-vivid' : ''}`}>
      <button type="button" className="card__poster" onClick={() => onShowDetails(movie)} aria-label={`About ${movie.title}`}>
        <Poster movie={movie} />
        {kept && <span className="card__badge" aria-hidden="true">In your memoir</span>}
      </button>
      <div className="card__body">
        <p className="card__title">{movie.title}</p>
        {meta.length > 0 && (
          <p className="card__meta" aria-label={movie.vote_average > 0 ? `${movie.release_year ?? ''} rated ${movie.vote_average.toFixed(1)} out of 10` : undefined}>
            {meta.join(' · ')}
          </p>
        )}
        <div className="card__actions">
          <button type="button" className="btn btn--small btn--ghost" onClick={() => onShowDetails(movie)}>
            Details
          </button>
          {onFindSimilar && (
            <button type="button" className="btn btn--small btn--ghost" onClick={() => onFindSimilar(movie)}>
              More like this
            </button>
          )}
          <MemoirButton movie={movie} />
        </div>
      </div>
    </li>
  );
}

export function MovieGrid({ movies, onShowDetails, onFindSimilar, vivid = false }) {
  return (
    <ul className="grid">
      {movies.map((m) => (
        <MovieCard key={m.tmdb_id} movie={m} onShowDetails={onShowDetails} onFindSimilar={onFindSimilar} vivid={vivid} />
      ))}
    </ul>
  );
}

/** Grey placeholder cards shown while a list loads. */
export function SkeletonGrid({ count = 8 }) {
  return (
    <ul className="grid" aria-hidden="true">
      {Array.from({ length: count }, (_, i) => (
        <li key={i} className="card card--skeleton">
          <div className="poster skeleton" />
          <div className="skeleton skeleton--line" />
          <div className="skeleton skeleton--line skeleton--short" />
        </li>
      ))}
    </ul>
  );
}
