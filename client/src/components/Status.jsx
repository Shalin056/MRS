export function Loading({ label = 'Loading…' }) {
  return (
    <p className="status" role="status">
      <span className="spinner" aria-hidden="true" /> {label}
    </p>
  );
}

export function ErrorMessage({ error }) {
  return (
    <p className="status status--error" role="alert">
      {error.message}
    </p>
  );
}

export function Empty({ children }) {
  return <p className="status">{children}</p>;
}
