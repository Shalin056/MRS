import { useEffect, useRef } from 'react';
import { api } from '../api/client.js';
import { useAsync } from '../hooks/useAsync.js';
import { MemoirButton, Poster } from './MovieCard.jsx';
import { ErrorMessage, Loading } from './Status.jsx';

const list = (items) => (items?.length ? items.join(', ') : null);

const languageNames = typeof Intl.DisplayNames === 'function' ? new Intl.DisplayNames(['en'], { type: 'language' }) : null;
function languageName(code) {
  if (!code) return null;
  try {
    return languageNames?.of(code) ?? code.toUpperCase();
  } catch {
    return code.toUpperCase();
  }
}

function duration(minutes) {
  if (!minutes) return null;
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  return [hours && `${hours} h`, mins && `${mins} min`].filter(Boolean).join(' ');
}

/** One label/value row, skipped when there is nothing to show. */
function Row({ label, children }) {
  if (children == null || children === '') return null;
  return (
    <>
      <dt>{label}</dt>
      <dd>{children}</dd>
    </>
  );
}

/** Pop-up with everything we know about one movie. */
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
    // A click outside the box (on the dark backdrop) closes it.
    <dialog ref={dialog} className="details" onClose={onClose} onClick={(event) => event.target === dialog.current && onClose()}>
      <button type="button" className="details__close" onClick={onClose} aria-label="Close">×</button>
      {loading && <Loading />}
      {error && <ErrorMessage error={error} />}
      {movie && (
        <article
          className="details__body"
          // The wide backdrop image is shown faintly behind the text (see --backdrop in theme.css).
          style={movie.backdrop_url ? /** @type {any} */ ({ '--backdrop': `url(${movie.backdrop_url})` }) : undefined}
        >
          <Poster movie={movie} className="details__poster" />
          <div className="details__text">
            <p className="eyebrow">Feature presentation</p>
            <h2>
              {movie.title} {movie.release_year && <small>({movie.release_year})</small>}
            </h2>
            {movie.tagline && <p className="details__tagline">“{movie.tagline}”</p>}

            <dl>
              <Row label="What it's about">{movie.overview}</Row>
              <Row label="Genre">{list(movie.genres)}</Row>
              <Row label="Rating">
                {movie.vote_average > 0 && `★ ${movie.vote_average.toFixed(1)} out of 10`}
                {movie.rating_count > 0 &&
                  ` · ${movie.rating_count.toLocaleString()} fans gave it ${movie.rating_mean.toFixed(1)} out of 5 stars`}
              </Row>
              <Row label="Length">{duration(movie.runtime)}</Row>
              <Row label="Language">{languageName(movie.original_language)}</Row>
              <Row label="Directed by">{list(movie.directors)}</Row>
              <Row label="Written by">{list(movie.writers)}</Row>
              <Row label="Starring">
                {movie.cast.length > 0 &&
                  movie.cast.map((person) => (person.character ? `${person.name} as ${person.character}` : person.name)).join(', ')}
              </Row>
              <Row label="Made by">{list(movie.production_companies)}</Row>
            </dl>

            <div className="details__actions">
              {onFindSimilar && (
                <button type="button" className="btn" onClick={() => onFindSimilar(movie)}>
                  Find movies like this
                </button>
              )}
              <MemoirButton movie={movie} withText />
            </div>
          </div>
        </article>
      )}
    </dialog>
  );
}
