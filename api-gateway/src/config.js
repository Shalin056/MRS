// Configuration from environment variables. The repo-root .env file is loaded
// for local development; in Docker the variables come from docker-compose.
//
// Like the Python service, a value that is set but wrong stops the gateway
// at start-up with a message naming the setting, instead of silently falling
// back to the default. A blank or missing value means "use the default".
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import dotenv from 'dotenv';

const here = dirname(fileURLToPath(import.meta.url));
dotenv.config({ path: resolve(here, '../../.env'), quiet: true });

const LOG_LEVELS = ['fatal', 'error', 'warn', 'info', 'debug', 'trace', 'silent'];
// LOG_LEVEL is shared with the Python service, so accept Python's names too.
const LOG_LEVEL_ALIASES = { warning: 'warn', critical: 'fatal' };

const isBlank = (raw) => raw === undefined || raw.trim() === '';

// A whole number within [min, max], or the default when unset.
function integer(env, name, fallback, { min = 1, max = 1_000_000 } = {}) {
  const raw = env[name];
  if (isBlank(raw)) return fallback;
  const value = Number(raw.trim());
  if (!Number.isInteger(value)) throw new Error(`Setting ${name}=${JSON.stringify(raw)} is not a whole number.`);
  if (value < min || value > max) throw new Error(`Setting ${name}=${value} must be between ${min} and ${max}.`);
  return value;
}

// One of a fixed set of words (case-insensitive), or the default when unset.
function oneOf(env, name, fallback, allowed) {
  const raw = env[name];
  if (isBlank(raw)) return fallback;
  const value = raw.trim().toLowerCase();
  if (!allowed.includes(value)) throw new Error(`Setting ${name}=${JSON.stringify(raw)} must be one of: ${allowed.join(', ')}.`);
  return value;
}

// An http(s) URL without a trailing slash, or the default when unset.
function httpUrl(env, name, fallback) {
  const raw = env[name];
  if (isBlank(raw)) return fallback;
  let url;
  try {
    url = new URL(raw.trim());
  } catch {
    throw new Error(`Setting ${name}=${JSON.stringify(raw)} is not a valid URL.`);
  }
  if (!['http:', 'https:'].includes(url.protocol)) throw new Error(`Setting ${name} must be an http or https URL.`);
  return raw.trim().replace(/\/+$/, '');
}

/**
 * Read every setting from `env` (process.env by default; tests pass their own
 * object, so the machine's environment can't leak into them).
 * Throws an Error naming the setting if a value is invalid.
 */
export function loadConfig(env = process.env) {
  return {
    port: integer(env, 'GATEWAY_PORT', 4000, { min: 1, max: 65_535 }),
    logLevel: oneOf(
      { LOG_LEVEL: LOG_LEVEL_ALIASES[env.LOG_LEVEL?.trim().toLowerCase()] ?? env.LOG_LEVEL },
      'LOG_LEVEL',
      'info',
      LOG_LEVELS,
    ),
    nodeEnv: env.NODE_ENV?.trim() || 'development',
    // Comma-separated list of website origins allowed to call the API from a browser.
    corsOrigins: (isBlank(env.CORS_ORIGINS) ? 'http://localhost:5173' : env.CORS_ORIGINS)
      .split(',')
      .map((origin) => origin.trim())
      .filter(Boolean),
    ml: {
      baseUrl: httpUrl(env, 'ML_SERVICE_URL', 'http://localhost:8000'),
      timeoutMs: integer(env, 'ML_TIMEOUT_MS', 5000, { min: 100, max: 120_000 }),
    },
    cache: {
      responseTtlMs: integer(env, 'CACHE_TTL_SECONDS', 600, { min: 1, max: 86_400 }) * 1000,
      responseMaxEntries: integer(env, 'CACHE_MAX_ENTRIES', 1000, { min: 1, max: 1_000_000 }),
    },
    rateLimit: {
      windowMs: integer(env, 'RATE_LIMIT_WINDOW_SECONDS', 60, { min: 1, max: 86_400 }) * 1000,
      max: integer(env, 'RATE_LIMIT_MAX', 120, { min: 1, max: 1_000_000 }),
    },
  };
}
