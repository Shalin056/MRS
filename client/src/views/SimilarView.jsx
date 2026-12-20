import { api } from '../api/client.js';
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

export function SimilarView({ movie, strategy, onSelectMovie, onStrategy, onShowDetails }) {
  const current = STRATEGIES.find((s) => s.id === strategy);

  return (
    <>
      <p className="lead">Tell us a movie you enjoyed and we'll find others you'll probably like.</p>
      <SearchBox onSelect={onSelectMovie} />

      {movie ? (
        <>
          <div
            className="segmented"
            role="radiogroup"
            aria-label="What kind of suggestions?"
            onKeyDown={arrowKeyHandler(STRATEGIES.map((s) => s.id), strategy, onStrategy)}
          >
            <span className="segmented__label">Show me:</span>
            {STRATEGIES.map((s) => (
              <button
                key={s.id}
                type="button"
                role="radio"
                data-id={s.id}
                aria-checked={s.id === strategy}
                tabIndex={s.id === strategy ? 0 : -1}
                className={s.id === strategy ? 'is-active' : ''}
                onClick={() => onStrategy(s.id)}
              >
                {s.label}
              </button>
            ))}
          </div>
          <p className="hint">{current.help}</p>

          <ResultsSection
            key={`${strategy}-${movie.tmdb_id}`}
            title={`If you liked ${movie.title}, try these`}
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
          title="Not sure where to start? Pick one of these favourites"
          load={(page, signal) => api.popular(undefined, page, { signal })}
          onShowDetails={onShowDetails}
          onFindSimilar={onSelectMovie}
        />
      )}
    </>
  );
}
