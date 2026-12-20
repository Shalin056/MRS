// Starts the gateway: reads the settings, creates the logger and the ML
// client, starts listening, and shuts down cleanly when asked to stop.
import pino from 'pino';
import { createApp } from './app.js';
import { createMlClient } from './clients/mlClient.js';
import { loadConfig } from './config.js';

let config;
try {
  config = loadConfig();
} catch (err) {
  // A bad setting: say which one and stop, rather than run with a surprise default.
  console.error(`Cannot start the API gateway: ${err.message}`);
  process.exit(1);
}
const logger = pino({
  level: config.logLevel,
  ...(config.nodeEnv === 'development' && { transport: { target: 'pino-pretty', options: { singleLine: true } } }),
});

const ml = createMlClient({
  baseUrl: config.ml.baseUrl,
  timeoutMs: config.ml.timeoutMs,
  cacheTtlMs: config.cache.responseTtlMs,
  cacheMaxEntries: config.cache.responseMaxEntries,
  logger,
});

const server = createApp({ config, ml, logger }).listen(config.port, () => {
  logger.info(`API gateway listening on http://localhost:${config.port} (ML service: ${config.ml.baseUrl})`);
});

// Finish in-flight requests before exiting (Docker sends SIGTERM on stop).
const shutdown = (signal) => {
  logger.info(`${signal} received, shutting down`);
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(1), 10_000).unref();
};
process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGINT', () => shutdown('SIGINT'));
