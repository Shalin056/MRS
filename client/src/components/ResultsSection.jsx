import { useState } from 'react';
import { useAsync } from '../hooks/useAsync.js';
import { MovieGrid } from './MovieCard.jsx';
import { Pagination } from './Pagination.jsx';
import { Empty, ErrorMessage, Loading } from './Status.jsx';

/**
 * Paged list of movies. `load(page, signal)` fetches one page.
 * Give it a `key` that changes with the query so paging restarts at 1.
 * `errorAction(error)` may return a button that helps the visitor recover.
 */
export function ResultsSection({ title, load, notice, errorAction, onShowDetails, onFindSimilar, emptyText = 'No movies found.' }) {
  const [page, setPage] = useState(1);
  const { data, loading, error } = useAsync((signal) => load(page, signal), [page]);

  const changePage = (p) => {
    setPage(p);
    document.getElementById('results-top')?.scrollIntoView({ behavior: 'smooth' });
  };

  return (
    <section className="results" aria-live="polite">
      <span id="results-top" />
      {title && <h2>{title}</h2>}
      {notice?.(data)}
      {loading && <Loading label="Finding movies for you…" />}
      {error && (
        <div className="status-box">
          <ErrorMessage error={error} />
          {errorAction?.(error)}
        </div>
      )}
      {data && !loading && (
        data.results.length ? (
          <>
            <MovieGrid movies={data.results} onShowDetails={onShowDetails} onFindSimilar={onFindSimilar} />
            <Pagination page={page} hasNext={data.pagination.has_next} onChange={changePage} />
          </>
        ) : (
          <Empty>{emptyText}</Empty>
        )
      )}
    </section>
  );
}
