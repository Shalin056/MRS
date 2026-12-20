// Configuration from environment variables. The repo-root .env file is loaded
// for local development; in Docker the variables come from docker-compose.
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import dotenv from 'dotenv';

const here = dirname(fileURLToPath(import.meta.url));
dotenv.config({ path: resolve(here, '../../.env'), quiet: true });

const int = (name, fallback) => {
  const value = Number.parseInt(process.env[name] ?? '', 10);
  return Number.isFinite(value) ? value : fallback;
};

export function loadConfig(env = process.env) {
  return {
    port: int('GATEWAY_PORT', 4000),
    logLevel: env.LOG_LEVEL?.toLowerCase() ?? 'info',
    nodeEnv: env.NODE_ENV ?? 'development',
    // Comma-separated list of origins allowed to call the API from a browser.
    corsOrigins: (env.CORS_ORIGINS ?? 'http://localhost:5173').split(',').map((s) => s.trim()),
    ml: {
      baseUrl: env.ML_SERVICE_URL ?? 'http://localhost:8000',
      timeoutMs: int('ML_TIMEOUT_MS', 5000),
    },
    tmdb: {
      apiKey: env.TMDB_API_KEY ?? '',
      baseUrl: env.TMDB_BASE_URL ?? 'https://api.themoviedb.org/3',
      imageBaseUrl: env.TMDB_IMAGE_BASE_URL ?? 'https://image.tmdb.org/t/p',
      timeoutMs: int('TMDB_TIMEOUT_MS', 3000),
      concurrency: int('TMDB_CONCURRENCY', 8),
    },
    cache: {
      responseTtlMs: int('CACHE_TTL_SECONDS', 600) * 1000,
      responseMaxEntries: int('CACHE_MAX_ENTRIES', 1000),
      posterTtlMs: int('POSTER_CACHE_TTL_SECONDS', 86400) * 1000,
    },
    rateLimit: {
      windowMs: int('RATE_LIMIT_WINDOW_SECONDS', 60) * 1000,
      max: int('RATE_LIMIT_MAX', 120),
    },
  };
}
