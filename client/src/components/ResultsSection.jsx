import { useState } from 'react';
import { useAsync } from '../hooks/useAsync.js';
import { MovieGrid, SkeletonGrid } from './MovieCard.jsx';
import { Pagination } from './Pagination.jsx';
import { Empty, ErrorMessage, Loading } from './Status.jsx';

/**
 * Paged list of movies. `load(page, signal)` fetches one page.
 * Give it a `key` that changes with the query so paging restarts at 1.
 * `errorAction(error)` may return a button that helps the visitor recover.
 * `vivid` shows the posters in colour (suggestions for the visitor's own pick).
 * `eyebrow` is a small typewriter-style label above the title.
 */
export function ResultsSection({
  title,
  load,
  onShowDetails,
  onFindSimilar,
  eyebrow = null,
  notice = null,
  errorAction = null,
  vivid = false,
  emptyText = 'No movies found.',
}) {
  const [page, setPage] = useState(1);
  const { data, loading, error } = useAsync((signal) => load(page, signal), [page]);

  const changePage = (newPage) => {
    setPage(newPage);
    document.getElementById('results-top')?.scrollIntoView({ behavior: 'smooth' });
  };

  return (
    <section className="results" aria-live="polite">
      <span id="results-top" />
      {eyebrow && <p className="eyebrow">{eyebrow}</p>}
      {title && <h2 className="section-title">{title}</h2>}
      {notice?.(data)}
      {loading && (
        <>
          <Loading label="Finding movies for you…" />
          <SkeletonGrid />
        </>
      )}
      {error && (
        <div className="status-box">
          <ErrorMessage error={error} />
          {errorAction?.(error)}
        </div>
      )}
      {data && !loading && (
        data.results.length ? (
          <>
            <MovieGrid movies={data.results} onShowDetails={onShowDetails} onFindSimilar={onFindSimilar} vivid={vivid} />
            <Pagination page={page} hasNext={data.pagination.has_next} onChange={changePage} />
          </>
        ) : (
          <Empty>{emptyText}</Empty>
        )
      )}
    </section>
  );
}
