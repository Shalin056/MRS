export function Poster({ movie, className = 'poster' }) {
  return movie.poster_url ? (
    <img className={className} src={movie.poster_url} alt={`${movie.title} poster`} loading="lazy" />
  ) : (
    <div className={`${className} poster--empty`} aria-hidden="true">🎬</div>
  );
}

export function MovieCard({ movie, onShowDetails, onFindSimilar }) {
  return (
    <li className="card">
      <button type="button" className="card__poster" onClick={() => onShowDetails(movie)} aria-label={`About ${movie.title}`}>
        <Poster movie={movie} />
      </button>
      <p className="card__title">
        {movie.title}
        {movie.release_year && <small> ({movie.release_year})</small>}
      </p>
      {movie.vote_average > 0 && (
        <p className="card__rating" aria-label={`Rated ${movie.vote_average} out of 10`}>★ {movie.vote_average.toFixed(1)}</p>
      )}
      <div className="card__actions">
        <button type="button" className="btn btn--small" onClick={() => onShowDetails(movie)}>
          About this movie
        </button>
        {onFindSimilar && (
          <button type="button" className="btn btn--small btn--ghost" onClick={() => onFindSimilar(movie)}>
            More like this
          </button>
        )}
      </div>
    </li>
  );
}

export function MovieGrid({ movies, onShowDetails, onFindSimilar }) {
  return (
    <ul className="grid">
      {movies.map((m) => (
        <MovieCard key={m.tmdb_id} movie={m} onShowDetails={onShowDetails} onFindSimilar={onFindSimilar} />
      ))}
    </ul>
  );
}
