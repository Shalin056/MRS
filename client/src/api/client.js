// Every call the website makes to the API lives here.
// All calls go through `request`, which turns an error reply into an ApiError
// with a message written for visitors (no technical words), plus the server's
// error code so the screens can react to it.

const BASE_URL = import.meta.env.VITE_API_URL ?? '/api/v1';

// What a visitor sees for each error code. Unknown codes get a generic line.
const FRIENDLY_MESSAGES = {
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

/** An API call that failed. `message` is safe to show visitors. */
export class ApiError extends Error {
  constructor(status, code) {
    super(FRIENDLY_MESSAGES[code] ?? GENERIC);
    this.status = status;
    this.code = code;
  }
}

/**
 * GET `path` with `params` added after the "?". Empty params are left out.
 * `signal` lets the caller cancel the request (e.g. when the visitor types again).
 * @param {string} path
 * @param {Record<string, any>} [params]
 * @param {{ signal?: AbortSignal }} [options]
 */
async function request(path, params = {}, { signal } = {}) {
  const search = new URLSearchParams();
  for (const [name, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') search.set(name, value);
  }
  const query = search.toString();
  let response;
  try {
    response = await fetch(`${BASE_URL}${path}${query ? `?${query}` : ''}`, { signal });
  } catch (err) {
    if (err.name === 'AbortError') throw err; // cancelled on purpose: not an error to show
    throw new ApiError(0, 'NETWORK_ERROR'); // no reply at all (offline, server down)
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, body?.error?.code ?? 'ERROR');
  return body;
}

const PAGE_SIZE = 10;

// The API calls the screens use. `opts` is { signal } (optional).
export const api = {
  searchMovies: (text, opts) => request('/movies/search', { q: text, limit: 8 }, opts),
  movie: (id, opts) => request(`/movies/${id}`, {}, opts),
  similar: (method, id, page, opts) => request(`/recommendations/${method}/${id}`, { page, page_size: PAGE_SIZE }, opts),
  forMovies: (ids, page, opts) => request('/recommendations/for-movies', { ids: ids.join(','), page, page_size: PAGE_SIZE }, opts),
  popular: (genre, page, opts) => request('/recommendations/popular', { genre, page, page_size: PAGE_SIZE }, opts),
  genres: (opts) => request('/genres', {}, opts),
};
