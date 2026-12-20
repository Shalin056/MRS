import { HttpError } from '../lib/errors.js';

// The last step for every failed request. Expected errors (HttpError) are sent
// as they are. Anything else is a bug: it is logged, and the visitor only sees a
// short "Something went wrong" (never the technical details).
export function errorHandler(err, req, res, _next) {
  if (err instanceof HttpError) {
    if (err.status >= 500) req.log?.error({ err }, err.message);
    return res.status(err.status).json(err.toJSON());
  }
  req.log?.error({ err }, 'Unhandled error');
  res.status(500).json({ error: { code: 'INTERNAL_ERROR', message: 'Something went wrong.', request_id: req.id } });
}
