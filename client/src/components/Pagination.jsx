export function Pagination({ page, hasNext, onChange }) {
  return (
    <nav className="pager" aria-label="Pages">
      <button type="button" className="btn btn--round" onClick={() => onChange(page - 1)} disabled={page <= 1} aria-label="Previous page">
        &lt;&lt;
      </button>
      <span className="pager__label">Page {page}</span>
      <button type="button" className="btn btn--round" onClick={() => onChange(page + 1)} disabled={!hasNext} aria-label="Next page">
        &gt;&gt;
      </button>
    </nav>
  );
}
