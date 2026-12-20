// Looks up poster / backdrop images on TMDB and attaches them to movies.
//
// Posters are presentation data, so failure is never fatal: if TMDB is slow,
// down, or no API key is configured, movies are returned with null images and
// the UI shows a placeholder. Results (including misses) are cached.
import { LRUCache } from 'lru-cache';
import { mapWithConcurrency } from '../lib/concurrency.js';

const MISS_TTL_MS = 60 * 60 * 1000; // retry a failed lookup after an hour

export function createPosterService({ apiKey, baseUrl, imageBaseUrl, timeoutMs, concurrency, ttlMs, logger, fetchImpl = fetch }) {
  const cache = new LRUCache({ max: 10000, ttl: ttlMs });
  const enabled = Boolean(apiKey);
  if (!enabled) logger?.warn('TMDB_API_KEY is not set: posters are disabled (placeholders will be shown)');

  const image = (size, path) => (path ? `${imageBaseUrl}/${size}${path}` : null);

  async function lookup(tmdbId) {
    if (!enabled) return { poster_url: null, backdrop_url: null };
    const cached = cache.get(tmdbId);
    if (cached) return cached;

    let images = { poster_url: null, backdrop_url: null };
    try {
      const url = `${baseUrl}/movie/${tmdbId}?api_key=${encodeURIComponent(apiKey)}&language=en-US`;
      const res = await fetchImpl(url, { signal: AbortSignal.timeout(timeoutMs) });
      if (res.ok) {
        const data = await res.json();
        images = { poster_url: image('w500', data.poster_path), backdrop_url: image('w1280', data.backdrop_path) };
        cache.set(tmdbId, images);
      } else {
        logger?.warn({ tmdbId, status: res.status }, 'TMDB lookup failed');
        cache.set(tmdbId, images, { ttl: MISS_TTL_MS });
      }
    } catch (err) {
      logger?.warn({ tmdbId, err: err.message }, 'TMDB lookup error');
      cache.set(tmdbId, images, { ttl: MISS_TTL_MS });
    }
    return images;
  }

  /** Return copies of `movies` with poster_url (and backdrop_url if asked) added. */
  async function enrich(movies, { backdrop = false } = {}) {
    return mapWithConcurrency(movies, concurrency, async (movie) => {
      const { poster_url, backdrop_url } = await lookup(movie.tmdb_id);
      return backdrop ? { ...movie, poster_url, backdrop_url } : { ...movie, poster_url };
    });
  }

  return { enrich, enabled };
}
