// Express application factory. Dependencies (ML client, poster service,
// logger) are injected so tests can swap them for fakes.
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

export function createApp({ config, ml, posters, logger }) {
  const app = express();
  app.disable('x-powered-by');
  app.set('trust proxy', 1); // behind nginx / a load balancer in Docker

  // Request id: reuse an incoming one or create one; echoed back and forwarded
  // to the ML service so a request can be followed through every log.
  app.use(
    pinoHttp({
      logger,
      genReqId: (req, res) => {
        const id = req.headers['x-request-id'] || randomUUID();
        res.setHeader('x-request-id', id);
        return id;
      },
      autoLogging: { ignore: (req) => req.url === '/health' },
    }),
  );
  app.use(helmet());
  app.use(cors({ origin: config.corsOrigins }));
  app.use(compression());

  app.get('/health', async (req, res) => {
    try {
      const upstream = await ml.get('/health', { requestId: req.id, useCache: false });
      res.json({ status: 'ok', gateway: 'ok', ml_service: upstream, posters: posters.enabled ? 'enabled' : 'disabled' });
    } catch (err) {
      res.status(503).json({ status: 'degraded', gateway: 'ok', ml_service: err.code ?? 'unreachable' });
    }
  });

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
  app.use('/api/v1', createV1Router({ ml, posters }));

  app.use((_req, _res, next) => next(notFound()));
  app.use(errorHandler);
  return app;
}
