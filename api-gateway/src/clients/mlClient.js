// HTTP client for the Python recommendation service.
//
// * Read-through cache: identical GETs within the TTL are served from memory.
// * In-flight de-duplication: concurrent identical requests share one upstream call.
// * Timeouts, and one retry on network failure (all calls are idempotent GETs).
// * Upstream 4xx errors are passed through with their original code/message.
import { LRUCache } from 'lru-cache';
import { HttpError, upstreamTimeout, upstreamUnavailable } from '../lib/errors.js';

export function createMlClient({ baseUrl, timeoutMs, cacheTtlMs, cacheMaxEntries, logger, fetchImpl = fetch }) {
  const cache = new LRUCache({ max: cacheMaxEntries, ttl: cacheTtlMs });
  const inFlight = new Map();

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

    const body = await response.json().catch(() => null);
    if (response.ok && body !== null) return body;
    if (response.status < 500 && body?.error) {
      throw new HttpError(response.status, body.error.code, body.error.message, body.error.details);
    }
    logger?.error({ path, status: response.status }, 'ML service error');
    throw new HttpError(502, 'ML_SERVICE_ERROR', 'The recommendation service failed to handle the request.');
  }

  async function get(path, { requestId, useCache = true } = {}) {
    if (useCache) {
      const hit = cache.get(path);
      if (hit !== undefined) return hit;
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
