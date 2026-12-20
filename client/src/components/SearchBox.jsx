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
  const [text, setText] = useState('');
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const query = useDebounce(text.trim(), 250);
  const listId = useId();

  const { data, loading, error } = useAsync((signal) => api.searchMovies(query, { signal }), [query], query.length > 0);
  const results = data?.results ?? [];

  const choose = (movie) => {
    setText(keepText ? movie.title : '');
    setOpen(false);
    setActive(-1);
    onSelect(movie);
  };

  const onKeyDown = (e) => {
    if (!open || !results.length) return;
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setActive((i) => (i + 1) % results.length);
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setActive((i) => (i <= 0 ? results.length - 1 : i - 1));
    } else if (e.key === 'Escape') {
      setOpen(false);
    }
  };

  const onSubmit = (e) => {
    e.preventDefault();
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
        onChange={(e) => {
          setText(e.target.value);
          setOpen(true);
          setActive(-1);
        }}
        onFocus={() => setOpen(true)}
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
                  {data.suggestions.map((s, i) => (
                    <span key={s}>
                      <button type="button" className="link" onMouseDown={(e) => { e.preventDefault(); setText(s); setOpen(true); }}>
                        {s}
                      </button>
                      {i < data.suggestions.length - 1 ? ', ' : '?'}
                    </span>
                  ))}
                </>
              )}
            </li>
          )}
          {results.map((m, i) => (
            <li
              key={m.tmdb_id}
              id={`${listId}-${i}`}
              role="option"
              aria-selected={i === active}
              className={`search__item${i === active ? ' is-active' : ''}`}
              onMouseDown={() => choose(m)}
            >
              {m.poster_url ? <img src={m.poster_url} alt="" loading="lazy" /> : <span className="search__noimg" />}
              <span>
                {m.title} {m.release_year && <small>({m.release_year})</small>}
              </span>
            </li>
          ))}
        </ul>
      )}
    </form>
  );
}
