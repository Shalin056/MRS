// Edge cases of the API gateway. Ids in test names (G1, G2, ...) refer to
// the edge-case appendix in README.md.
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import pino from 'pino';
import request from 'supertest';
import { createApp } from '../src/app.js';
import { createMlClient } from '../src/clients/mlClient.js';
import { loadConfig } from '../src/config.js';
import { HttpError } from '../src/lib/errors.js';

const logger = pino({ level: 'silent' });
const config = { ...loadConfig({}), rateLimit: { windowMs: 60_000, max: 1000 } };
const page = { strategy: 'x', results: [], pagination: { page: 1, page_size: 10, total: 0, has_next: false } };

// A fake ML service that answers every path with `page` and records the calls.
function recordingMl(answer = () => page) {
  const calls = [];
  return { calls, get: async (path) => { calls.push(path); return answer(path); } };
}
const appWith = (ml, overrides = {}) => createApp({ config: { ...config, ...overrides }, ml, logger });
const get = (ml, url, overrides) => request(appWith(ml, overrides)).get(url);

describe('G1 movie ids', () => {
  for (const bad of ['0', '-1', '1.5', 'abc', '1e30', '2147483648', '%20']) {
    it(`rejects "${bad}" without calling the ML service`, async () => {
      const ml = recordingMl();
      const res = await get(ml, `/api/v1/movies/${bad}`);
      assert.equal(res.status, 400);
      assert.equal(res.body.error.code, 'VALIDATION_ERROR');
      assert.equal(ml.calls.length, 0);
    });
  }
  it('accepts the largest allowed id', async () => {
    const ml = recordingMl();
    assert.equal((await get(ml, '/api/v1/movies/2147483647')).status, 200);
    assert.equal(ml.calls[0], '/movies/2147483647');
  });
});

describe('G2 paging', () => {
  for (const q of ['page=0', 'page=101', 'page=abc', 'page_size=0', 'page_size=51', 'page=1&page=2']) {
    it(`rejects ?${q}`, async () => {
      assert.equal((await get(recordingMl(), `/api/v1/recommendations/hybrid/155?${q}`)).status, 400);
    });
  }
  it('fills in defaults and drops unknown parameters', async () => {
    const ml = recordingMl();
    await get(ml, '/api/v1/recommendations/hybrid/155?debug=1&admin=true');
    assert.equal(ml.calls[0], '/recommendations/hybrid/155?page=1&page_size=10');
  });
});

describe('G3 search text', () => {
  for (const [label, q] of [['missing', ''], ['only spaces', 'q=%20%20%20'], ['101 characters', `q=${'a'.repeat(101)}`], ['limit 26', 'q=a&limit=26']]) {
    it(`rejects ${label}`, async () => {
      assert.equal((await get(recordingMl(), `/api/v1/movies/search?${q}`)).status, 400);
    });
  }
  it('accepts 100 characters and trims surrounding spaces', async () => {
    const ml = recordingMl(() => ({ query: '', results: [], suggestions: [] }));
    assert.equal((await get(ml, `/api/v1/movies/search?q=${'a'.repeat(100)}`)).status, 200);
    await get(ml, '/api/v1/movies/search?q=%20%20up%20%20');
    assert.equal(ml.calls[1], '/movies/search?q=up&limit=8');
  });
  it('forwards special characters safely encoded', async () => {
    const ml = recordingMl(() => ({ query: '', results: [], suggestions: [] }));
    await get(ml, `/api/v1/movies/search?q=${encodeURIComponent('Tom & Jerry #1 ?x=/../')}`);
    assert.equal(ml.calls[0], '/movies/search?q=Tom+%26+Jerry+%231+%3Fx%3D%2F..%2F&limit=8');
  });
});

describe('G4 favourites list', () => {
  for (const ids of ['', '0', '01', '1,', ',1', '1,,2', '1, 2', '12345678901', Array(11).fill(1).join(',')]) {
    it(`rejects ids="${ids}"`, async () => {
      assert.equal((await get(recordingMl(), `/api/v1/recommendations/for-movies?ids=${encodeURIComponent(ids)}`)).status, 400);
    });
  }
  it('accepts ten ids', async () => {
    const ids = Array.from({ length: 10 }, (_, i) => i + 1).join(',');
    assert.equal((await get(recordingMl(), `/api/v1/recommendations/for-movies?ids=${ids}`)).status, 200);
  });
});

describe('G5 other parameters', () => {
  it('rejects an unknown method name', async () => {
    assert.equal((await get(recordingMl(), '/api/v1/recommendations/magic/155')).status, 400);
  });
  it('trims the genre and limits its length', async () => {
    const ml = recordingMl();
    await get(ml, '/api/v1/recommendations/popular?genre=%20Drama%20');
    assert.equal(ml.calls[0], '/recommendations/popular?page=1&page_size=10&genre=Drama');
    assert.equal((await get(ml, `/api/v1/recommendations/popular?genre=${'x'.repeat(41)}`)).status, 400);
  });
});

describe('G6 recommendation service failures', () => {
  const failing = (fetchImpl) => createMlClient({ baseUrl: 'http://ml', timeoutMs: 50, cacheTtlMs: 60_000, cacheMaxEntries: 10, fetchImpl });

  it('passes "not found" through with its code', async () => {
    const ml = { get: async () => { throw new HttpError(404, 'MOVIE_NOT_FOUND', 'No movie'); } };
    const res = await get(ml, '/api/v1/movies/5');
    assert.deepEqual([res.status, res.body.error.code], [404, 'MOVIE_NOT_FOUND']);
  });
  it('turns a crash (500) into 502 ML_SERVICE_ERROR', async () => {
    const ml = failing(async () => new Response('Internal Server Error', { status: 500 }));
    await assert.rejects(ml.get('/x'), (error) => error.status === 502 && error.code === 'ML_SERVICE_ERROR');
  });
  it('treats an unreadable success reply as an error, not as empty data', async () => {
    const ml = failing(async () => new Response('<html>proxy page</html>', { status: 200 }));
    await assert.rejects(ml.get('/x'), (error) => error.code === 'ML_SERVICE_ERROR');
  });
  it('reports a timeout as 504 ML_SERVICE_TIMEOUT', async () => {
    const ml = failing(async () => { const error = new Error('slow'); error.name = 'TimeoutError'; throw error; });
    await assert.rejects(ml.get('/x'), (error) => error.status === 504 && error.code === 'ML_SERVICE_TIMEOUT');
  });
  it('does not cache failures: the next call tries again', async () => {
    let calls = 0;
    const ml = failing(async () => { calls += 1; return calls === 1 ? new Response('', { status: 500 }) : new Response('{"ok":1}'); });
    await assert.rejects(ml.get('/x'));
    assert.deepEqual(await ml.get('/x'), { ok: 1 });
  });
  it('keeps different queries apart in the cache', async () => {
    const ml = failing(async (url) => new Response(JSON.stringify({ url })));
    assert.notDeepEqual(await ml.get('/a?page=1'), await ml.get('/a?page=2'));
  });
  it('expires cached answers after the TTL', async () => {
    let calls = 0;
    const ml = createMlClient({ baseUrl: 'http://ml', timeoutMs: 50, cacheTtlMs: 20, cacheMaxEntries: 10, fetchImpl: async () => new Response(JSON.stringify({ calls: ++calls })) });
    await ml.get('/x');
    await new Promise((resolve) => setTimeout(resolve, 40));
    assert.deepEqual(await ml.get('/x'), { calls: 2 });
  });
  it('never caches the health check', async () => {
    let calls = 0;
    const ml = failing(async () => new Response(JSON.stringify({ calls: ++calls })));
    await ml.get('/health', { useCache: false });
    assert.deepEqual(await ml.get('/health', { useCache: false }), { calls: 2 });
  });
});

describe('G7 safety and housekeeping', () => {
  it('hides internal errors behind a generic 500 with a request id', async () => {
    const ml = { get: async () => { throw new TypeError("Cannot read properties of undefined (reading 'x')"); } };
    const res = await get(ml, '/api/v1/genres');
    assert.equal(res.status, 500);
    assert.equal(res.body.error.code, 'INTERNAL_ERROR');
    assert.ok(res.body.error.request_id);
    assert.ok(!JSON.stringify(res.body).includes('Cannot read'));
  });
  it('answers unknown routes and wrong methods with JSON 404', async () => {
    for (const res of [await get(recordingMl(), '/api/v2/genres'), await request(appWith(recordingMl())).post('/api/v1/genres')]) {
      assert.equal(res.status, 404);
      assert.equal(res.body.error.code, 'NOT_FOUND');
    }
  });
  it('sends security headers and hides the framework', async () => {
    const res = await get(recordingMl(() => []), '/api/v1/genres');
    assert.equal(res.headers['x-content-type-options'], 'nosniff');
    assert.ok(res.headers['content-security-policy']);
    assert.equal(res.headers['x-powered-by'], undefined);
  });
  it('allows the configured site origin only (CORS)', async () => {
    const app = appWith(recordingMl(() => []), { corsOrigins: ['http://localhost:5173'] });
    const ok = await request(app).get('/api/v1/genres').set('Origin', 'http://localhost:5173');
    const other = await request(app).get('/api/v1/genres').set('Origin', 'https://evil.example');
    assert.equal(ok.headers['access-control-allow-origin'], 'http://localhost:5173');
    assert.equal(other.headers['access-control-allow-origin'], undefined);
  });
  it('creates a request id when the caller sends none', async () => {
    const res = await get(recordingMl(() => []), '/api/v1/genres');
    assert.match(res.headers['x-request-id'], /^[0-9a-f-]{36}$/);
  });
  it('reuses a sensible incoming request id and forwards it', async () => {
    let forwarded;
    const ml = { get: async (_path, { requestId }) => { forwarded = requestId; return []; } };
    const res = await request(appWith(ml)).get('/api/v1/genres').set('x-request-id', 'trace-42.a:b');
    assert.equal(res.headers['x-request-id'], 'trace-42.a:b');
    assert.equal(forwarded, 'trace-42.a:b');
  });
  for (const [what, bad] of [['a 10,000-character id', 'x'.repeat(10_000)], ['spaces and quotes', 'a b "c" <d>']]) {
    it(`replaces ${what} with a fresh request id`, async () => {
      const res = await request(appWith(recordingMl(() => []))).get('/api/v1/genres').set('x-request-id', bad);
      assert.match(res.headers['x-request-id'], /^[0-9a-f-]{36}$/);
    });
  }
  it('rate limit replies are JSON and say when to retry', async () => {
    const app = appWith(recordingMl(() => []), { rateLimit: { windowMs: 60_000, max: 1 } });
    await request(app).get('/api/v1/genres');
    const res = await request(app).get('/api/v1/genres');
    assert.equal(res.status, 429);
    assert.equal(res.body.error.code, 'RATE_LIMITED');
    assert.ok(res.headers.ratelimit || res.headers['ratelimit-policy']);
  });
  it('does not rate limit the health check', async () => {
    const app = appWith({ get: async () => ({ status: 'ok' }) }, { rateLimit: { windowMs: 60_000, max: 1 } });
    for (let attempt = 0; attempt < 3; attempt += 1) assert.equal((await request(app).get('/health')).status, 200);
  });
});

describe('G8 settings', () => {
  it('uses the settings it is given, not the machine environment', () => {
    process.env.RATE_LIMIT_MAX = '7';
    try {
      const config = loadConfig({ GATEWAY_PORT: '9999', RATE_LIMIT_MAX: '5', CACHE_TTL_SECONDS: '30' });
      assert.equal(config.port, 9999);
      assert.equal(config.rateLimit.max, 5);
      assert.equal(config.cache.responseTtlMs, 30_000);
    } finally {
      delete process.env.RATE_LIMIT_MAX;
    }
  });
  it('uses defaults for missing or blank settings', () => {
    const config = loadConfig({ GATEWAY_PORT: '  ', LOG_LEVEL: '' });
    assert.equal(config.port, 4000);
    assert.equal(config.logLevel, 'info');
    assert.deepEqual(config.corsOrigins, ['http://localhost:5173']);
  });
  for (const [name, value, why] of [
    ['RATE_LIMIT_MAX', 'abc', /not a whole number/],
    ['RATE_LIMIT_MAX', '1.5', /not a whole number/],
    ['GATEWAY_PORT', '70000', /between 1 and 65535/],
    ['ML_TIMEOUT_MS', '0', /between 100 and 120000/],
    ['LOG_LEVEL', 'loud', /must be one of/],
    ['ML_SERVICE_URL', 'not a url', /not a valid URL/],
    ['ML_SERVICE_URL', 'ftp://x', /http or https/],
  ]) {
    it(`refuses ${name}=${value} with a message naming it`, () => {
      assert.throws(() => loadConfig({ [name]: value }), (err) => err.message.includes(name) && why.test(err.message));
    });
  }
  it("accepts Python's log level names and cleans up URLs and origins", () => {
    const config = loadConfig({ LOG_LEVEL: 'WARNING', ML_SERVICE_URL: 'http://ml:8000/', CORS_ORIGINS: 'http://a.test, http://b.test,' });
    assert.equal(config.logLevel, 'warn');
    assert.equal(config.ml.baseUrl, 'http://ml:8000');
    assert.deepEqual(config.corsOrigins, ['http://a.test', 'http://b.test']);
  });
});
