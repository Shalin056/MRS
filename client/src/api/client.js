// Thin wrapper around the gateway's REST API. All calls go through `request`,
// which turns error responses into ApiError with the server's code/message.

const BASE_URL = import.meta.env.VITE_API_URL ?? '/api/v1';

export class ApiError extends Error {
  constructor(status, code, message) {
    super(message);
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
    throw new ApiError(0, 'NETWORK_ERROR', 'Could not reach the server. Is it running?');
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(response.status, body?.error?.code ?? 'ERROR', body?.error?.message ?? 'Request failed.');
  }
  return body;
}

export const api = {
  searchMovies: (q, opts) => request('/movies/search', { q, limit: 8 }, opts),
  movie: (id, opts) => request(`/movies/${id}`, {}, opts),
  similar: (strategy, id, page, opts) => request(`/recommendations/${strategy}/${id}`, { page, page_size: 10 }, opts),
  popular: (genre, page, opts) => request('/recommendations/popular', { genre, page, page_size: 10 }, opts),
  genres: (opts) => request('/genres', {}, opts),
  sampleUsers: (opts) => request('/users/sample', { limit: 8 }, opts),
  user: (id, opts) => request(`/users/${id}`, {}, opts),
  forUser: (id, page, opts) => request(`/users/${id}/recommendations`, { page, page_size: 10 }, opts),
};
