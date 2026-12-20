// Builds the gateway: the public front door of the API.
// It adds security headers, logging and a rate limit, then passes each request
// on to the recommendation service (through the ML client). The ML client and
// logger are passed in, so tests can use fake ones.
import { randomUUID } from 'node:crypto';
import compression from 'compression';
import cors from 'cors';
import express from 'express';
import { rateLimit } from 'express-rate-limit';
import helmet from 'helmet';
import { pinoHttp } from 'pino-http';
import { notFound } from './lib/errors.js';
import { errorHandler } from './middleware/errorHandler.js';
import { createV1Router } from './routes/v1.js';

// An incoming request id is only reused if it looks like an id (a UUID, a hex
// string...). Anything else, such as a 10 KB value or text with spaces and
// quotes, could flood or confuse the logs, so it is replaced by a fresh one.
const SAFE_REQUEST_ID = /^[\w.:-]{1,128}$/;

/**
 * Build the Express app. `config` comes from loadConfig(), `ml` is the client
 * from createMlClient() (or a fake in tests), `logger` a pino logger.
 *
 * Each `app.use(...)` adds a step every request goes through, in this order:
 * request id and logging, security headers, which websites may call us (CORS),
 * compression, /health (not rate limited), the rate limit, the /api/v1
 * routes, a "not found" reply, and last the error handler.
 */
export function createApp({ config, ml, logger }) {
  const app = express();
  app.disable('x-powered-by');
  app.set('trust proxy', 1); // behind nginx / a load balancer in Docker

  // Request id: reuse an incoming one or create one; echoed back and forwarded
  // to the ML service so a request can be followed through every log.
  app.use(
    pinoHttp({
      logger,
      genReqId: (req, res) => {
        const incoming = req.headers['x-request-id'];
        const id = typeof incoming === 'string' && SAFE_REQUEST_ID.test(incoming) ? incoming : randomUUID();
        res.setHeader('x-request-id', id);
        return id;
      },
      autoLogging: { ignore: (req) => req.url === '/health' },
    }),
  );
  app.use(helmet()); // standard security headers
  app.use(cors({ origin: config.corsOrigins })); // only our website may call the API from a browser
  app.use(compression()); // gzip the replies

  // Is everything up? Used by Docker and monitoring.
  app.get('/health', async (req, res) => {
    try {
      const upstream = await ml.get('/health', { requestId: req.id, useCache: false });
      res.json({ status: 'ok', gateway: 'ok', ml_service: upstream });
    } catch (err) {
      res.status(503).json({ status: 'degraded', gateway: 'ok', ml_service: err.code ?? 'unreachable' });
    }
  });

  // At most RATE_LIMIT_MAX requests per minute from one visitor.
  app.use(
    '/api',
    rateLimit({
      windowMs: config.rateLimit.windowMs,
      limit: config.rateLimit.max,
      standardHeaders: 'draft-7',
      legacyHeaders: false,
      handler: (_req, res) =>
        res.status(429).json({ error: { code: 'RATE_LIMITED', message: 'Too many requests, slow down a little.' } }),
    }),
  );
  app.use('/api/v1', createV1Router({ ml }));

  app.use((_req, _res, next) => next(notFound())); // no route matched
  app.use(errorHandler);
  return app;
}
