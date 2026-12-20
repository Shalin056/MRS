// Tells the type checker about `req.valid`, which middleware/validate.js adds
// to every request: the checked values of the address.
import 'express';

declare module 'express-serve-static-core' {
  interface Request {
    valid: { params?: any; query?: any };
  }
}
