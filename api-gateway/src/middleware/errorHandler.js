import { HttpError } from '../lib/errors.js';

// Central error handler: known errors keep their status/code; anything else is
// logged with the request id and reported as a generic 500 (no stack traces leak).
export function errorHandler(err, req, res, _next) {
  if (err instanceof HttpError) {
    if (err.status >= 500) req.log?.error({ err }, err.message);
    return res.status(err.status).json(err.toJSON());
  }
  req.log?.error({ err }, 'Unhandled error');
  res.status(500).json({ error: { code: 'INTERNAL_ERROR', message: 'Something went wrong.', request_id: req.id } });
}
