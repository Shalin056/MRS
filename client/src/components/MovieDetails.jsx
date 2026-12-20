import { useEffect, useRef } from 'react';
import { api } from '../api/client.js';
import { useAsync } from '../hooks/useAsync.js';
import { Poster } from './MovieCard.jsx';
import { ErrorMessage, Loading } from './Status.jsx';

const list = (items) => (items?.length ? items.join(', ') : '—');

/** Modal dialog with everything we know about one movie. */
export function MovieDetails({ movieId, onClose, onFindSimilar }) {
  const dialog = useRef(null);
  const { data: movie, loading, error } = useAsync((signal) => api.movie(movieId, { signal }), [movieId]);

  // Open as a modal on mount. No close() in a cleanup: that fires the dialog's
  // "close" event (-> onClose), which in React StrictMode's mount/unmount/mount
  // check would immediately dismiss it. Unmounting removes the dialog anyway.
  useEffect(() => {
    if (dialog.current && !dialog.current.open) dialog.current.showModal?.();
  }, []);

  return (
    <dialog ref={dialog} className="details" onClose={onClose} onClick={(e) => e.target === dialog.current && onClose()}>
      <button type="button" className="details__close" onClick={onClose} aria-label="Close">×</button>
      {loading && <Loading />}
      {error && <ErrorMessage error={error} />}
      {movie && (
        <article
          className="details__body"
          style={movie.backdrop_url ? { '--backdrop': `url(${movie.backdrop_url})` } : undefined}
        >
          <Poster movie={movie} className="details__poster" />
          <div>
            <h2>
              {movie.title} {movie.release_year && <small>({movie.release_year})</small>}
            </h2>
            {movie.tagline && <p className="details__tagline">“{movie.tagline}”</p>}

            <dl>
              <dt>Genres</dt>
              <dd>{list(movie.genres)}</dd>
              <dt>Overview</dt>
              <dd>{movie.overview}</dd>
              <dt>Rating</dt>
              <dd>
                {movie.vote_average != null ? `${movie.vote_average}/10 on TMDB` : '—'}
                {movie.rating_mean != null &&
                  ` · ${movie.rating_mean}/5 from ${movie.rating_count.toLocaleString()} MovieLens ratings`}
              </dd>
              <dt>Runtime</dt>
              <dd>{movie.runtime ? `${movie.runtime} minutes` : '—'}</dd>
              <dt>Original language</dt>
              <dd>{movie.original_language?.toUpperCase()}</dd>
              <dt>Director</dt>
              <dd>{list(movie.directors)}</dd>
              <dt>Writers</dt>
              <dd>{list(movie.writers)}</dd>
              <dt>Cast</dt>
              <dd>
                {movie.cast.length
                  ? movie.cast.map((c) => (c.character ? `${c.name} (${c.character})` : c.name)).join(', ')
                  : '—'}
              </dd>
              <dt>Production companies</dt>
              <dd>{list(movie.production_companies)}</dd>
            </dl>

            {onFindSimilar && (
              <button type="button" className="btn" onClick={() => onFindSimilar(movie)}>
                Recommend movies like this
              </button>
            )}
          </div>
        </article>
      )}
    </dialog>
  );
}
