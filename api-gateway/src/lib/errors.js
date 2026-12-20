// Every error the API returns has the shape:
//   { "error": { "code": "SOME_CODE", "message": "Human readable", "details"?: [...] } }

export class HttpError extends Error {
  constructor(status, code, message, details) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }

  toJSON() {
    const error = { code: this.code, message: this.message };
    if (this.details) error.details = this.details;
    return { error };
  }
}

export const notFound = (message = 'Route not found.') => new HttpError(404, 'NOT_FOUND', message);

export const upstreamUnavailable = () =>
  new HttpError(503, 'ML_SERVICE_UNAVAILABLE', 'The recommendation service is not reachable. Please try again shortly.');

export const upstreamTimeout = () =>
  new HttpError(504, 'ML_SERVICE_TIMEOUT', 'The recommendation service took too long to respond.');
