// Version 1 of the public API: every web address under /api/v1.
// Each route checks its input (with zod), then asks the recommendation service.
import { Router } from 'express';
import { z } from 'zod';
import { validate } from '../middleware/validate.js';

// Ids are positive whole numbers that fit in 32 bits (TMDB and MovieLens ids
// are far smaller). This also rejects 1e30, which JavaScript would print as
// "1e+30" in the forwarded URL.
const id = z.coerce.number().int().positive().max(2_147_483_647);
// Every list can be paged: ?page=2&page_size=10
const paging = {
  page: z.coerce.number().int().min(1).max(100).default(1),
  page_size: z.coerce.number().int().min(1).max(50).default(10),
};
// Build "?a=1&b=2" from the validated values (skipping unset ones), safely encoded.
function queryString(params) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined) search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : '';
}

/**
 * The /api/v1 router. Every route validates its input, then forwards a clean
 * request to the ML service and returns its JSON unchanged (movies already
 * carry their poster URLs). Express 5 passes errors thrown by these async
 * handlers to the error handler, so no try/catch is needed here.
 */
export function createV1Router({ ml }) {
  const router = Router();
  // Ask the recommendation service, passing on the request id for the logs.
  const call = (req, path) => ml.get(path, { requestId: req.id });

  router.get('/genres', async (req, res) => {
    res.json(await call(req, '/genres'));
  });

  router.get(
    '/movies/search',
    validate({
      query: z.object({
        q: z.string().trim().min(1).max(100),
        limit: z.coerce.number().int().min(1).max(25).default(8),
      }),
    }),
    async (req, res) => {
      res.json(await call(req, `/movies/search${queryString(req.valid.query)}`));
    },
  );

  router.get('/movies/:id', validate({ params: z.object({ id }) }), async (req, res) => {
    res.json(await call(req, `/movies/${req.valid.params.id}`));
  });

  router.get(
    '/recommendations/popular',
    validate({ query: z.object({ ...paging, genre: z.string().trim().min(1).max(40).optional() }) }),
    async (req, res) => {
      res.json(await call(req, `/recommendations/popular${queryString(req.valid.query)}`));
    },
  );

  router.get(
    '/recommendations/for-movies',
    validate({
      query: z.object({
        ids: z.string().regex(/^[1-9]\d{0,9}(,[1-9]\d{0,9}){0,9}$/, 'Expected 1-10 comma-separated movie ids'),
        ...paging,
      }),
    }),
    async (req, res) => {
      res.json(await call(req, `/recommendations/for-movies${queryString(req.valid.query)}`));
    },
  );

  router.get(
    '/recommendations/:strategy/:id',
    validate({
      params: z.object({ strategy: z.enum(['content', 'collaborative', 'hybrid']), id }),
      query: z.object(paging),
    }),
    async (req, res) => {
      const { strategy, id: movieId } = req.valid.params;
      res.json(await call(req, `/recommendations/${strategy}/${movieId}${queryString(req.valid.query)}`));
    },
  );

  router.get(
    '/users/sample',
    validate({ query: z.object({ limit: z.coerce.number().int().min(1).max(50).default(8) }) }),
    async (req, res) => {
      res.json(await call(req, `/users/sample${queryString(req.valid.query)}`));
    },
  );

  router.get('/users/:id', validate({ params: z.object({ id }) }), async (req, res) => {
    res.json(await call(req, `/users/${req.valid.params.id}`));
  });

  router.get(
    '/users/:id/recommendations',
    validate({ params: z.object({ id }), query: z.object(paging) }),
    async (req, res) => {
      res.json(await call(req, `/users/${req.valid.params.id}/recommendations${queryString(req.valid.query)}`));
    },
  );

  return router;
}
