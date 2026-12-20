import { api } from '../api/client.js';
import { MemoirButton, Poster } from '../components/MovieCard.jsx';
import { ResultsSection } from '../components/ResultsSection.jsx';
import { SearchBox } from '../components/SearchBox.jsx';
import { arrowKeyHandler } from '../hooks/useArrowKeys.js';

// Plain-language names for the three recommendation methods. The API ids
// (hybrid / content / collaborative) never appear on screen.
export const STRATEGIES = [
  { id: 'hybrid', label: 'Best picks', help: 'Our best guess: similar story and cast, plus what fans liked. A great place to start.' },
  { id: 'content', label: 'Similar story & cast', help: 'Same kind of story, genre, actors or director.' },
  { id: 'collaborative', label: 'Fans also liked', help: 'Movies that people who loved this one also loved.' },
];

/**
 * "Discover": pick a movie you liked, get similar ones. Until a movie is
 * picked the page is a black-and-white hero; the picked movie and its
 * suggestions then appear in colour.
 */
export function SimilarView({ movie, strategy, onSelectMovie, onStrategy, onShowDetails }) {
  const current = STRATEGIES.find((option) => option.id === strategy);

  return (
    <>
      <section className={`hero${movie ? ' hero--compact' : ''}`}>
        {!movie && <p className="eyebrow">Tonight's feature is up to you</p>}
        {!movie && (
          <h1 className="hero__title">
            Every story you loved, <em>remembered</em>.
          </h1>
        )}
        <p className="lead">Tell us a movie you enjoyed and we'll find others you'll probably like.</p>
        <SearchBox onSelect={onSelectMovie} />
      </section>

      {movie ? (
        <>
          <section className="feature is-vivid" aria-label={`Now showing: ${movie.title}`}>
            <Poster movie={movie} className="feature__poster" />
            <div className="feature__text">
              <p className="eyebrow">Now showing</p>
              <h2 className="feature__title">
                {movie.title} {movie.release_year && <small>({movie.release_year})</small>}
              </h2>
              <div className="feature__actions">
                <button type="button" className="btn btn--ghost" onClick={() => onShowDetails(movie)}>
                  About this movie
                </button>
                <MemoirButton movie={movie} withText />
              </div>
              <div
                className="segmented"
                role="radiogroup"
                aria-label="What kind of suggestions?"
                onKeyDown={arrowKeyHandler(STRATEGIES.map((option) => option.id), strategy, onStrategy)}
              >
                {STRATEGIES.map((option) => (
                  <button
                    key={option.id}
                    type="button"
                    role="radio"
                    data-id={option.id}
                    aria-checked={option.id === strategy}
                    tabIndex={option.id === strategy ? 0 : -1}
                    className={option.id === strategy ? 'is-active' : ''}
                    onClick={() => onStrategy(option.id)}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
              <p className="hint">{current.help}</p>
            </div>
          </section>

          <ResultsSection
            key={`${strategy}-${movie.tmdb_id}`}
            eyebrow="Because you picked it"
            title={`If you liked ${movie.title}, try these`}
            vivid
            load={(page, signal) => api.similar(strategy, movie.tmdb_id, page, { signal })}
            notice={(data) =>
              data?.fallback === 'content' && (
                <p className="notice">
                  Not many people have rated this movie yet, so these are based on its story, genre and cast.
                </p>
              )
            }
            errorAction={(error) =>
              error.code === 'NOT_ENOUGH_RATINGS' && (
                <button type="button" className="btn" onClick={() => onStrategy('content')}>
                  Show similar story &amp; cast instead
                </button>
              )
            }
            onShowDetails={onShowDetails}
            onFindSimilar={onSelectMovie}
          />
        </>
      ) : (
        // Something to click straight away instead of an empty page.
        <ResultsSection
          eyebrow="The classics"
          title="Not sure where to start? Pick one of these favourites"
          load={(page, signal) => api.popular(undefined, page, { signal })}
          onShowDetails={onShowDetails}
          onFindSimilar={onSelectMovie}
        />
      )}
    </>
  );
}
