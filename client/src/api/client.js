// Thin wrapper around the gateway's REST API. All calls go through `request`,
// which turns error responses into ApiError carrying a message written for
// visitors (no technical wording) plus the server's code for the UI to act on.

const BASE_URL = import.meta.env.VITE_API_URL ?? '/api/v1';

// What a visitor sees for each error code. Unknown codes get a generic line.
const FRIENDLY = {
  NETWORK_ERROR: "We can't reach the server right now. Please check your connection and try again.",
  ML_SERVICE_UNAVAILABLE: 'Recommendations are taking a short break. Please try again in a moment.',
  ML_SERVICE_TIMEOUT: 'That took too long. Please try again.',
  ML_SERVICE_ERROR: 'Something went wrong on our side. Please try again.',
  INTERNAL_ERROR: 'Something went wrong on our side. Please try again.',
  RATE_LIMITED: "You're going a little fast! Wait a few seconds and try again.",
  MOVIE_NOT_FOUND: "We couldn't find that movie.",
  NOT_ENOUGH_RATINGS: 'Not enough people have rated this movie yet to know what its fans also like.',
  VALIDATION_ERROR: "That didn't look quite right. Please try again.",
};
const GENERIC = 'Something went wrong. Please try again.';

export class ApiError extends Error {
  constructor(status, code) {
    super(FRIENDLY[code] ?? GENERIC);
    this.status = status;
    this.code = code;
  }
}

async function request(path, params = {}, { signal } = {}) {
  const query = new URLSearchParams(
    Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ''),
  ).toString();
  let response;
  try {
    response = await fetch(`${BASE_URL}${path}${query ? `?${query}` : ''}`, { signal });
  } catch (err) {
    if (err.name === 'AbortError') throw err;
    throw new ApiError(0, 'NETWORK_ERROR');
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, body?.error?.code ?? 'ERROR');
  return body;
}

const PAGE_SIZE = 10;

export const api = {
  searchMovies: (q, opts) => request('/movies/search', { q, limit: 8 }, opts),
  movie: (id, opts) => request(`/movies/${id}`, {}, opts),
  similar: (method, id, page, opts) => request(`/recommendations/${method}/${id}`, { page, page_size: PAGE_SIZE }, opts),
  forMovies: (ids, page, opts) => request('/recommendations/for-movies', { ids: ids.join(','), page, page_size: PAGE_SIZE }, opts),
  popular: (genre, page, opts) => request('/recommendations/popular', { genre, page, page_size: PAGE_SIZE }, opts),
  genres: (opts) => request('/genres', {}, opts),
};
