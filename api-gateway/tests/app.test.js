import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import pino from 'pino';
import request from 'supertest';
import { createApp } from '../src/app.js';
import { createMlClient } from '../src/clients/mlClient.js';
import { loadConfig } from '../src/config.js';
import { HttpError } from '../src/lib/errors.js';
import { createPosterService } from '../src/services/posterService.js';

const logger = pino({ level: 'silent' });
const config = { ...loadConfig({}), rateLimit: { windowMs: 60_000, max: 1000 } };

const movie = (tmdb_id, title) => ({ tmdb_id, title, release_year: 2008, genres: ['Action'], vote_average: 8 });
const page = (results) => ({ strategy: 'content', results, pagination: { page: 1, page_size: 10, total: results.length, has_next: false } });

function fakeMl(routes) {
  const calls = [];
  return {
    calls,
    async get(path) {
      calls.push(path);
      const handler = routes[path.split('?')[0]];
      if (!handler) throw new HttpError(404, 'MOVIE_NOT_FOUND', 'not found');
      return typeof handler === 'function' ? handler(path) : handler;
    },
  };
}
const fakePosters = { enabled: true, enrich: async (ms) => ms.map((m) => ({ ...m, poster_url: `poster/${m.tmdb_id}` })) };

const appWith = (ml, posters = fakePosters, overrides = {}) =>
  createApp({ config: { ...config, ...overrides }, ml, posters, logger });

describe('API gateway', () => {
  it('returns recommendations with posters attached', async () => {
    const ml = fakeMl({ '/recommendations/content/155': page([movie(272, 'Batman Begins')]) });
    const res = await request(appWith(ml)).get('/api/v1/recommendations/content/155?page=1&page_size=5');
    assert.equal(res.status, 200);
    assert.equal(res.body.results[0].poster_url, 'poster/272');
    assert.equal(ml.calls[0], '/recommendations/content/155?page=1&page_size=5');
  });

  it('rejects invalid input before calling the ML service', async () => {
    const ml = fakeMl({});
    const res = await request(appWith(ml)).get('/api/v1/recommendations/magic/abc?page=0');
    assert.equal(res.status, 400);
    assert.equal(res.body.error.code, 'VALIDATION_ERROR');
    assert.deepEqual(res.body.error.details.map((d) => d.field).sort(), ['id', 'page', 'strategy']);
    assert.equal(ml.calls.length, 0);
  });

  it('recommends from a list of favourite movies', async () => {
    const ml = fakeMl({ '/recommendations/for-movies': page([movie(863, 'Toy Story 2')]) });
    const ok = await request(appWith(ml)).get('/api/v1/recommendations/for-movies?ids=862,12');
    assert.equal(ok.status, 200);
    assert.equal(ok.body.results[0].poster_url, 'poster/863');
    assert.match(ml.calls[0], /^\/recommendations\/for-movies\?ids=862%2C12/);

    const bad = await request(appWith(ml)).get('/api/v1/recommendations/for-movies?ids=1;drop');
    assert.equal(bad.status, 400);
  });

  it('passes through upstream not-found errors', async () => {
    const res = await request(appWith(fakeMl({}))).get('/api/v1/movies/1');
    assert.equal(res.status, 404);
    assert.equal(res.body.error.code, 'MOVIE_NOT_FOUND');
  });

  it('reports degraded health when the ML service is down', async () => {
    const ml = { get: async () => { throw new HttpError(503, 'ML_SERVICE_UNAVAILABLE', 'down'); } };
    const res = await request(appWith(ml)).get('/health');
    assert.equal(res.status, 503);
    assert.equal(res.body.status, 'degraded');
  });

  it('propagates request ids', async () => {
    const ml = fakeMl({ '/genres': ['Action'] });
    const res = await request(appWith(ml)).get('/api/v1/genres').set('x-request-id', 'abc-123');
    assert.equal(res.headers['x-request-id'], 'abc-123');
  });

  it('returns JSON 404 for unknown routes', async () => {
    const res = await request(appWith(fakeMl({}))).get('/api/v1/nope');
    assert.equal(res.status, 404);
    assert.equal(res.body.error.code, 'NOT_FOUND');
  });

  it('rate limits clients', async () => {
    const app = appWith(fakeMl({ '/genres': [] }), fakePosters, { rateLimit: { windowMs: 60_000, max: 2 } });
    await request(app).get('/api/v1/genres');
    await request(app).get('/api/v1/genres');
    const res = await request(app).get('/api/v1/genres');
    assert.equal(res.status, 429);
    assert.equal(res.body.error.code, 'RATE_LIMITED');
  });
});

describe('ML client', () => {
  const okFetch = (counter) => async () => {
    counter.n += 1;
    return new Response(JSON.stringify({ ok: true }), { status: 200 });
  };

  it('caches responses and de-duplicates concurrent calls', async () => {
    const counter = { n: 0 };
    const ml = createMlClient({ baseUrl: 'http://x', timeoutMs: 1000, cacheTtlMs: 60_000, cacheMaxEntries: 10, fetchImpl: okFetch(counter) });
    await Promise.all([ml.get('/a'), ml.get('/a'), ml.get('/a')]);
    await ml.get('/a');
    assert.equal(counter.n, 1);
  });

  it('retries once on network failure, then reports unavailable', async () => {
    let calls = 0;
    const failing = async () => { calls += 1; throw new TypeError('fetch failed'); };
    const ml = createMlClient({ baseUrl: 'http://x', timeoutMs: 1000, cacheTtlMs: 1, cacheMaxEntries: 1, fetchImpl: failing });
    await assert.rejects(ml.get('/a'), (err) => err.code === 'ML_SERVICE_UNAVAILABLE');
    assert.equal(calls, 2);
  });
});

describe('Poster service', () => {
  it('degrades to null posters when TMDB fails, and caches lookups', async () => {
    let calls = 0;
    const fetchImpl = async () => { calls += 1; return new Response('{}', { status: 500 }); };
    const posters = createPosterService({ apiKey: 'k', baseUrl: 'http://t', imageBaseUrl: 'http://i', timeoutMs: 100, concurrency: 2, ttlMs: 60_000, fetchImpl });
    const [a] = await posters.enrich([movie(1, 'A')]);
    await posters.enrich([movie(1, 'A')]);
    assert.equal(a.poster_url, null);
    assert.equal(calls, 1);
  });

  it('builds image URLs from TMDB paths', async () => {
    const fetchImpl = async () => new Response(JSON.stringify({ poster_path: '/p.jpg', backdrop_path: '/b.jpg' }));
    const posters = createPosterService({ apiKey: 'k', baseUrl: 'http://t', imageBaseUrl: 'http://i', timeoutMs: 100, concurrency: 2, ttlMs: 60_000, fetchImpl });
    const [m] = await posters.enrich([movie(1, 'A')], { backdrop: true });
    assert.equal(m.poster_url, 'http://i/w500/p.jpg');
    assert.equal(m.backdrop_url, 'http://i/w1280/b.jpg');
  });

  it('is disabled without an API key', async () => {
    const posters = createPosterService({ apiKey: '', baseUrl: '', imageBaseUrl: '', timeoutMs: 1, concurrency: 1, ttlMs: 1 });
    assert.equal(posters.enabled, false);
    const [m] = await posters.enrich([movie(1, 'A')]);
    assert.equal(m.poster_url, null);
  });
});
