import { useId, useState } from 'react';
import { api } from '../api/client.js';
import { useAsync } from '../hooks/useAsync.js';
import { useDebounce } from '../hooks/useDebounce.js';

/**
 * Movie title search with live suggestions (keyboard accessible).
 * `keepText`: leave the chosen title in the box (true) or clear it (false,
 * handy when adding several favourites in a row).
 */
export function SearchBox({ onSelect, placeholder = 'Type a movie you loved, like Casablanca', buttonLabel = 'Find movies', keepText = true, label = 'Movie title' }) {
  const [text, setText] = useState(''); // what is typed in the box
  const [open, setOpen] = useState(false); // is the suggestion list showing?
  const [active, setActive] = useState(-1); // which suggestion is highlighted (-1 = none)
  const query = useDebounce(text.trim(), 250); // search once typing pauses for 250 ms
  const listId = useId(); // a unique id, linking the box to its list for screen readers

  const { data, loading, error } = useAsync((signal) => api.searchMovies(query, { signal }), [query], query.length > 0);
  const results = data?.results ?? [];

  const choose = (movie) => {
    setText(keepText ? movie.title : '');
    setOpen(false);
    setActive(-1);
    onSelect(movie);
  };

  // Up and Down move through the suggestions; Escape closes the list.
  const onKeyDown = (event) => {
    if (!open || !results.length) return;
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      setActive((position) => (position + 1) % results.length);
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      setActive((position) => (position <= 0 ? results.length - 1 : position - 1));
    } else if (event.key === 'Escape') {
      setOpen(false);
    }
  };

  // Enter (or the button) picks the highlighted suggestion, or else the first one.
  const onSubmit = (event) => {
    event.preventDefault();
    const pick = results[active >= 0 ? active : 0];
    if (pick) choose(pick);
    else setOpen(true);
  };

  return (
    <form className="search" role="search" onSubmit={onSubmit}>
      <input
        type="text"
        placeholder={placeholder}
        aria-label={label}
        role="combobox"
        aria-expanded={open && results.length > 0}
        aria-controls={listId}
        aria-activedescendant={active >= 0 ? `${listId}-${active}` : undefined}
        autoComplete="off"
        maxLength={100}
        value={text}
        onChange={(event) => {
          setText(event.target.value);
          setOpen(true);
          setActive(-1);
        }}
        onFocus={() => setOpen(true)}
        // Close a moment later, so a click on a suggestion still counts.
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        onKeyDown={onKeyDown}
      />
      <button type="submit" className="btn">{buttonLabel}</button>

      {open && query && (
        <ul className="search__list" id={listId} role="listbox">
          {loading && !results.length && <li className="search__hint">Searching…</li>}
          {error && <li className="search__hint">{error.message}</li>}
          {!loading && !error && !results.length && (
            <li className="search__hint">
              We couldn't find "{query}".
              {data?.suggestions?.length > 0 && (
                <>
                  {' '}Did you mean{' '}
                  {data.suggestions.map((title, position) => (
                    <span key={title}>
                      <button type="button" className="link" onMouseDown={(event) => { event.preventDefault(); setText(title); setOpen(true); }}>
                        {title}
                      </button>
                      {position < data.suggestions.length - 1 ? ', ' : '?'}
                    </span>
                  ))}
                </>
              )}
            </li>
          )}
          {results.map((movie, position) => (
            <li
              key={movie.tmdb_id}
              id={`${listId}-${position}`}
              role="option"
              aria-selected={position === active}
              className={`search__item${position === active ? ' is-active' : ''}`}
              onMouseDown={() => choose(movie)}
            >
              {movie.poster_url ? <img src={movie.poster_url} alt="" loading="lazy" /> : <span className="search__noimg" />}
              <span>
                {movie.title} {movie.release_year && <small>({movie.release_year})</small>}
              </span>
            </li>
          ))}
        </ul>
      )}
    </form>
  );
}
