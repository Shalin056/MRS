import { api } from '../api/client.js';
import { Poster } from '../components/MovieCard.jsx';
import { ResultsSection } from '../components/ResultsSection.jsx';
import { SearchBox } from '../components/SearchBox.jsx';
import { FULL_COLOUR_AT, MAX_MEMOIR, useMemoir } from '../memoir/MemoirContext.jsx';

const EXAMPLE = [
  { tmdb_id: 862, title: 'Toy Story', release_year: 1995, poster_url: 'https://image.tmdb.org/t/p/w500/uXDfjJbdP4ijW5hWSBrPrlKpxab.jpg' },
  { tmdb_id: 12, title: 'Finding Nemo', release_year: 2003, poster_url: 'https://image.tmdb.org/t/p/w500/eHuGQ10FUzK1mdOY69wF5pGgEf5.jpg' },
  { tmdb_id: 9806, title: 'The Incredibles', release_year: 2004, poster_url: 'https://image.tmdb.org/t/p/w500/2LqaLgk4Z226KkgPJuiOQ58wvrm.jpg' },
];

function joinTitles(movies) {
  const titles = movies.map((movie) => movie.title);
  if (titles.length <= 2) return titles.join(' and ');
  if (titles.length === 3) return `${titles[0]}, ${titles[1]} and ${titles[2]}`;
  return `${titles[0]}, ${titles[1]} and ${titles.length - 2} more`;
}

/** How much colour the memoir has brought back, as a small meter. */
function ColourMeter({ count }) {
  const filled = Math.min(count, FULL_COLOUR_AT);
  const text = count >= FULL_COLOUR_AT
    ? 'Full colour restored.'
    : `${FULL_COLOUR_AT - count} more ${FULL_COLOUR_AT - count === 1 ? 'movie' : 'movies'} until full colour.`;
  return (
    <div className="meter">
      <div className="meter__bar" role="progressbar" aria-label="Colour restored" aria-valuemin={0} aria-valuemax={FULL_COLOUR_AT} aria-valuenow={filled}>
        <span style={{ width: `${(filled / FULL_COLOUR_AT) * 100}%` }} />
      </div>
      <p className="meter__text">{text}</p>
    </div>
  );
}

/**
 * "My memoir": the movies the visitor loved, and suggestions that fit all of
 * them. No account needed; it is remembered in this browser only.
 */
export function MemoirView({ onShowDetails, onSelectMovie }) {
  const memoir = useMemoir();
  const { items } = memoir;

  // A saved movie can disappear when the movie data is refreshed. The server
  // skips such ids and lists them; drop them here and say so.
  const load = async (page, signal) => {
    const data = await api.forMovies(items.map((movie) => movie.tmdb_id), page, { signal });
    const gone = items.filter((movie) => data.ignored_ids?.includes(movie.tmdb_id));
    if (gone.length) {
      memoir.setMessage(`${gone.map((movie) => movie.title).join(', ')} ${gone.length === 1 ? 'is' : 'are'} no longer available, so we removed ${gone.length === 1 ? 'it' : 'them'}.`);
      memoir.removeIds(data.ignored_ids);
    }
    return data;
  };

  return (
    <>
      <section className="hero hero--compact">
        <p className="eyebrow">Your memoir</p>
        <h1 className="hero__title hero__title--small">
          The stories you <em>loved</em>.
        </h1>
        <p className="lead">
          Add a few movies you love and we'll suggest what to watch next. Every movie you add brings a little colour back.
        </p>
        <ColourMeter count={items.length} />
        {memoir.full ? (
          <p className="hint">That's the maximum of {MAX_MEMOIR} movies. Remove one to add another.</p>
        ) : (
          <SearchBox onSelect={memoir.add} keepText={false} buttonLabel="Add" label="Add a movie you love" placeholder="Add a movie you love, like Casablanca" />
        )}
      </section>

      {items.length > 0 ? (
        <>
          <ul className="memoir-list" aria-label="Your memoir">
            {items.map((movie) => (
              <li key={movie.tmdb_id} className="memoir-item is-vivid">
                <button type="button" className="memoir-item__poster" onClick={() => onShowDetails(movie)} aria-label={`About ${movie.title}`}>
                  <Poster movie={movie} />
                </button>
                <span className="memoir-item__title">{movie.title}</span>
                <button type="button" className="memoir-item__remove" onClick={() => memoir.remove(movie.tmdb_id)} aria-label={`Remove ${movie.title}`}>
                  ×
                </button>
              </li>
            ))}
          </ul>
          <button type="button" className="link" onClick={() => memoir.replace([])}>Start over</button>

          <ResultsSection
            key={items.map((movie) => movie.tmdb_id).join(',')}
            eyebrow="Picked for you"
            title={`Because you love ${joinTitles(items)}`}
            vivid
            load={load}
            errorAction={(error) =>
              error.code === 'MOVIE_NOT_FOUND' && (
                <button type="button" className="btn" onClick={() => memoir.replace([])}>Start a new list</button>
              )
            }
            onShowDetails={onShowDetails}
            onFindSimilar={onSelectMovie}
          />
        </>
      ) : (
        <p className="status">
          Your memoir is empty, so everything is still in black and white.{' '}
          <button type="button" className="link" onClick={() => memoir.replace(EXAMPLE)}>
            See an example
          </button>
        </p>
      )}
    </>
  );
}
