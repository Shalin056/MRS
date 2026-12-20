// Checks a request's inputs (the parts of the address) before the route runs.
// Bad input gets a clear 400 reply and never reaches the recommendation service.
import { HttpError } from '../lib/errors.js';

/**
 * Use it in a route like `validate({ query: z.object({ q: z.string() }) })`.
 * `params` are the parts of the path (/movies/:id), `query` the part after ?.
 * The checked (and converted) values end up in req.valid.params / req.valid.query.
 * If anything is wrong, the reply is 400 VALIDATION_ERROR listing every bad field.
 */
export const validate = (schemas) => (req, _res, next) => {
  req.valid = {};
  const details = [];
  for (const part of ['params', 'query']) {
    if (!schemas[part]) continue;
    const result = schemas[part].safeParse(req[part] ?? {});
    if (result.success) {
      req.valid[part] = result.data;
    } else {
      for (const issue of result.error.issues) {
        details.push({ field: issue.path.join('.') || part, message: issue.message });
      }
    }
  }
  if (details.length) return next(new HttpError(400, 'VALIDATION_ERROR', 'Invalid request.', details));
  next();
};
