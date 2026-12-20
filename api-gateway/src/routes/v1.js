// Version 1 of the public API, mounted at /api/v1.
import { Router } from 'express';
import { z } from 'zod';
import { validate } from '../middleware/validate.js';

const id = z.coerce.number().int().positive();
const paging = {
  page: z.coerce.number().int().min(1).max(100).default(1),
  page_size: z.coerce.number().int().min(1).max(50).default(10),
};
const qs = (params) => {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) if (value !== undefined) search.set(key, String(value));
  const s = search.toString();
  return s ? `?${s}` : '';
};

export function createV1Router({ ml, posters }) {
  const router = Router();
  const call = (req, path) => ml.get(path, { requestId: req.id });

  // Recommendation lists: fetch from the ML service, then attach posters.
  const withPosters = async (body) => ({ ...body, results: await posters.enrich(body.results) });

  router.get('/genres', async (req, res) => {
    res.json(await call(req, '/genres'));
  });

  router.get(
    '/movies/search',
    validate({ query: z.object({ q: z.string().trim().min(1).max(100), limit: z.coerce.number().int().min(1).max(25).default(8) }) }),
    async (req, res) => {
      res.json(await withPosters(await call(req, `/movies/search${qs(req.valid.query)}`)));
    },
  );

  router.get('/movies/:id', validate({ params: z.object({ id }) }), async (req, res) => {
    const movie = await call(req, `/movies/${req.valid.params.id}`);
    const [withImages] = await posters.enrich([movie], { backdrop: true });
    res.json(withImages);
  });

  router.get(
    '/recommendations/popular',
    validate({ query: z.object({ ...paging, genre: z.string().trim().min(1).max(40).optional() }) }),
    async (req, res) => {
      res.json(await withPosters(await call(req, `/recommendations/popular${qs(req.valid.query)}`)));
    },
  );

  router.get(
    '/recommendations/for-movies',
    validate({
      query: z.object({
        ids: z.string().regex(/^\d+(,\d+){0,9}$/, 'Expected 1-10 comma-separated movie ids'),
        ...paging,
      }),
    }),
    async (req, res) => {
      res.json(await withPosters(await call(req, `/recommendations/for-movies${qs(req.valid.query)}`)));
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
      res.json(await withPosters(await call(req, `/recommendations/${strategy}/${movieId}${qs(req.valid.query)}`)));
    },
  );

  router.get('/users/sample', validate({ query: z.object({ limit: z.coerce.number().int().min(1).max(50).default(8) }) }), async (req, res) => {
    res.json(await call(req, `/users/sample${qs(req.valid.query)}`));
  });

  router.get('/users/:id', validate({ params: z.object({ id }) }), async (req, res) => {
    const profile = await call(req, `/users/${req.valid.params.id}`);
    res.json({ ...profile, favourites: await posters.enrich(profile.favourites) });
  });

  router.get(
    '/users/:id/recommendations',
    validate({ params: z.object({ id }), query: z.object(paging) }),
    async (req, res) => {
      res.json(await withPosters(await call(req, `/users/${req.valid.params.id}/recommendations${qs(req.valid.query)}`)));
    },
  );

  return router;
}
