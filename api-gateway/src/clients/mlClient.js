// Talks to the Python recommendation service.
//
// * Remembers answers (a cache): the same question within 10 minutes is
//   answered from memory, without asking the service again.
// * If the same question arrives twice at the same moment, the service is
//   only asked once and both get the answer.
// * Gives up after a timeout, and retries once if the connection failed
//   (safe, because every call only reads data).
// * The service's own errors (e.g. "movie not found") are passed on unchanged.
import { LRUCache } from 'lru-cache';
import { HttpError, upstreamTimeout, upstreamUnavailable } from '../lib/errors.js';

// Turn the service's HTTP reply into a result or an HttpError. A 2xx with a
// JSON body is the answer; a 4xx with our error shape is passed through as
// is; anything else (5xx, an HTML error page from a proxy...) becomes a 502.
async function readReply(response, path, logger) {
  const body = await response.json().catch(() => null);
  if (response.ok && body !== null) return body;
  if (response.status < 500 && body?.error) {
    throw new HttpError(response.status, body.error.code, body.error.message, body.error.details);
  }
  logger?.error({ path, status: response.status }, 'ML service error');
  throw new HttpError(502, 'ML_SERVICE_ERROR', 'The recommendation service failed to handle the request.');
}

/**
 * Create the client. Options: baseUrl and timeoutMs of the ML service, the
 * response cache's TTL and size, an optional pino logger, and fetchImpl (tests
 * pass a fake). Returns { get(path, { requestId, useCache }), cacheSize() }.
 */
export function createMlClient({ baseUrl, timeoutMs, cacheTtlMs, cacheMaxEntries, logger, fetchImpl = fetch }) {
  const cache = new LRUCache({ max: cacheMaxEntries, ttl: cacheTtlMs });
  const inFlight = new Map(); // questions being asked right now: path -> its pending answer

  // One call to the service; a failed connection is retried once.
  async function request(path, requestId, attempt = 1) {
    let response;
    try {
      response = await fetchImpl(`${baseUrl}${path}`, {
        headers: { accept: 'application/json', ...(requestId && { 'x-request-id': requestId }) },
        signal: AbortSignal.timeout(timeoutMs),
      });
    } catch (err) {
      if (err.name === 'TimeoutError') throw upstreamTimeout();
      if (attempt < 2) {
        logger?.warn({ path, err: err.message }, 'ML service call failed, retrying once');
        return request(path, requestId, attempt + 1);
      }
      throw upstreamUnavailable();
    }
    return readReply(response, path, logger);
  }

  /**
   * Ask the service (or answer from the cache). Failures are never cached, so the next call tries again.
   * @param {string} path  e.g. "/movies/155"
   * @param {{ requestId?: string, useCache?: boolean }} [options]
   */
  async function get(path, { requestId, useCache = true } = {}) {
    if (useCache) {
      const remembered = cache.get(path);
      if (remembered !== undefined) return remembered;
    }
    if (inFlight.has(path)) return inFlight.get(path);

    const promise = request(path, requestId)
      .then((body) => {
        if (useCache) cache.set(path, body);
        return body;
      })
      .finally(() => inFlight.delete(path));
    inFlight.set(path, promise);
    return promise;
  }

  return { get, cacheSize: () => cache.size };
}
