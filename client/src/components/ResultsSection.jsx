import { useState } from 'react';
import { useAsync } from '../hooks/useAsync.js';
import { MovieGrid } from './MovieCard.jsx';
import { Pagination } from './Pagination.jsx';
import { Empty, ErrorMessage, Loading } from './Status.jsx';

/**
 * Generic paged list of recommendations. `load(page, signal)` fetches one page.
 * Give it a `key` that changes with the query so paging restarts at 1.
 */
export function ResultsSection({ title, load, notice, onShowDetails, onFindSimilar, emptyText = 'No recommendations found.' }) {
  const [page, setPage] = useState(1);
  const { data, loading, error } = useAsync((signal) => load(page, signal), [page]);

  return (
    <section className="results" aria-live="polite">
      {title && <h2>{title}</h2>}
      {notice?.(data)}
      {loading && <Loading label="Finding movies…" />}
      {error && <ErrorMessage error={error} />}
      {data && !loading && (
        data.results.length ? (
          <>
            <MovieGrid movies={data.results} onShowDetails={onShowDetails} onFindSimilar={onFindSimilar} />
            <Pagination page={page} hasNext={data.pagination.has_next} onChange={setPage} />
          </>
        ) : (
          <Empty>{emptyText}</Empty>
        )
      )}
    </section>
  );
}
