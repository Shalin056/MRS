export function Pagination({ page, hasNext, onChange }) {
  if (page <= 1 && !hasNext) return null;
  return (
    <nav className="pager" aria-label="More results">
      <button type="button" className="btn" onClick={() => onChange(page - 1)} disabled={page <= 1}>
        ← Previous
      </button>
      <span className="pager__label">Page {page}</span>
      <button type="button" className="btn" onClick={() => onChange(page + 1)} disabled={!hasNext}>
        Show more →
      </button>
    </nav>
  );
}
