// Validates req.params / req.query against zod schemas and stores the parsed,
// typed values on req.valid. Bad input never reaches the ML service.
import { HttpError } from '../lib/errors.js';

/**
 * Middleware factory: `schemas` is { params?, query? } of zod schemas. On
 * success the parsed values are in req.valid.params / req.valid.query; on
 * failure a 400 VALIDATION_ERROR lists every bad field.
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
