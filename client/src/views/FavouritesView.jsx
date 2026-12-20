import { useEffect, useState } from 'react';
import { api } from '../api/client.js';
import { ResultsSection } from '../components/ResultsSection.jsx';
import { SearchBox } from '../components/SearchBox.jsx';

const MAX_FAVOURITES = 10;
const STORAGE_KEY = 'mrs:favourites';

const EXAMPLE = [
  { tmdb_id: 862, title: 'Toy Story' },
  { tmdb_id: 12, title: 'Finding Nemo' },
  { tmdb_id: 9806, title: 'The Incredibles' },
];

const isValid = (m) =>
  m && Number.isInteger(m.tmdb_id) && m.tmdb_id > 0 && typeof m.title === 'string' && m.title.trim() !== '';

/** The saved list, ignoring anything broken (edited by hand, old format...). */
export function loadSaved(storage = globalThis.localStorage) {
  try {
    const saved = JSON.parse(storage.getItem(STORAGE_KEY));
    if (!Array.isArray(saved)) return [];
    const seen = new Set();
    return saved
      .filter((m) => isValid(m) && !seen.has(m.tmdb_id) && seen.add(m.tmdb_id))
      .slice(0, MAX_FAVOURITES);
  } catch {
    return [];
  }
}

function joinTitles(movies) {
  const t = movies.map((m) => m.title);
  if (t.length <= 2) return t.join(' and ');
  if (t.length === 3) return `${t[0]}, ${t[1]} and ${t[2]}`;
  return `${t[0]}, ${t[1]} and ${t.length - 2} more`;
}

/**
 * "Picks for you": the visitor lists a few movies they love and gets
 * suggestions that fit all of them. No account or sign-up needed; the list is
 * remembered in this browser only.
 */
export function FavouritesView({ onShowDetails, onSelectMovie }) {
  const [favourites, setFavourites] = useState(() => loadSaved());
  const [message, setMessage] = useState('');

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(favourites));
    } catch {
      /* private mode or storage full: the list just won't be remembered */
    }
  }, [favourites]);

  const add = (movie) => {
    if (favourites.some((m) => m.tmdb_id === movie.tmdb_id)) {
      setMessage(`${movie.title} is already in your list.`);
      return;
    }
    setMessage('');
    setFavourites((list) => (list.length >= MAX_FAVOURITES ? list : [...list, { tmdb_id: movie.tmdb_id, title: movie.title }]));
  };
  const remove = (id) => {
    setMessage('');
    setFavourites((list) => list.filter((m) => m.tmdb_id !== id));
  };

  // A saved movie can disappear when the movie data is refreshed. The server
  // skips such ids and lists them; drop them here and say so.
  const load = async (page, signal) => {
    const data = await api.forMovies(favourites.map((m) => m.tmdb_id), page, { signal });
    if (data.ignored_ids?.length) {
      const gone = favourites.filter((m) => data.ignored_ids.includes(m.tmdb_id));
      setMessage(`${gone.map((m) => m.title).join(', ')} ${gone.length === 1 ? 'is' : 'are'} no longer available, so we removed ${gone.length === 1 ? 'it' : 'them'}.`);
      setFavourites((list) => list.filter((m) => !data.ignored_ids.includes(m.tmdb_id)));
    }
    return data;
  };
  const full = favourites.length >= MAX_FAVOURITES;

  return (
    <>
      <p className="lead">Add a few movies you love and we'll suggest what to watch next.</p>
      {full ? (
        <p className="hint">That's the maximum of {MAX_FAVOURITES} movies. Remove one to add another.</p>
      ) : (
        <SearchBox onSelect={add} keepText={false} buttonLabel="Add" label="Add a movie you love" placeholder="Add a movie you love, e.g. Titanic" />
      )}
      {message && <p className="notice" role="status">{message}</p>}

      {favourites.length > 0 ? (
        <>
          <ul className="favourites" aria-label="Movies you love">
            {favourites.map((m) => (
              <li key={m.tmdb_id} className="favourite">
                {m.title}
                <button type="button" onClick={() => remove(m.tmdb_id)} aria-label={`Remove ${m.title}`}>×</button>
              </li>
            ))}
          </ul>
          <button type="button" className="link" onClick={() => { setMessage(''); setFavourites([]); }}>Start over</button>

          <ResultsSection
            key={favourites.map((m) => m.tmdb_id).join(',')}
            title={`Because you love ${joinTitles(favourites)}`}
            load={load}
            errorAction={(error) =>
              error.code === 'MOVIE_NOT_FOUND' && (
                <button type="button" className="btn" onClick={() => setFavourites([])}>Start a new list</button>
              )
            }
            onShowDetails={onShowDetails}
            onFindSimilar={onSelectMovie}
          />
        </>
      ) : (
        <p className="status">
          The more movies you add, the better your picks get.{' '}
          <button type="button" className="link" onClick={() => setFavourites(EXAMPLE)}>
            See an example
          </button>
        </p>
      )}
    </>
  );
}
