# API reference

Public base URL: `http://localhost:4000/api/v1` (in development the client reaches it
through the Vite proxy at `http://localhost:5173/api/v1`; with Docker at `http://localhost:8080/api/v1`).

The recommendation service behind the gateway exposes the same paths without the
`/api/v1` prefix, with interactive docs at <http://localhost:8000/docs> while it runs.

## Conventions

- Movies are identified by their **TMDB id** (e.g. `155` = *The Dark Knight*).
- Lists are paged: `page` (1-based, max 100) and `page_size` (1–50, default 10).
  Responses include `pagination: { page, page_size, total, has_next }`.
- Movies in lists carry `poster_url` (TMDB image URL, or `null` when unavailable).
- Errors always look like this:

  ```json
  { "error": { "code": "MOVIE_NOT_FOUND", "message": "No movie with id 1 in the catalog." } }
  ```

| Status | Codes |
|---|---|
| 400 | `VALIDATION_ERROR` (with `details: [{ field, message }]`), `UNKNOWN_GENRE` |
| 404 | `NOT_FOUND`, `MOVIE_NOT_FOUND`, `USER_NOT_FOUND`, `NOT_ENOUGH_RATINGS` |
| 429 | `RATE_LIMITED` (120 requests / minute / IP by default) |
| 502–504 | `ML_SERVICE_ERROR`, `ML_SERVICE_UNAVAILABLE`, `ML_SERVICE_TIMEOUT` |

Every response has an `x-request-id` header; quote it when reporting a problem.

## Endpoints

### `GET /health` (gateway root, not under `/api/v1`)

`200` with the status of both services and whether posters are enabled, or `503` with
`status: "degraded"` if the recommendation service is down.

### `GET /movies/search?q=dark knight&limit=8`

Partial, case- and accent-insensitive title search, best match first.

```json
{
  "query": "dark knight",
  "results": [{ "tmdb_id": 155, "title": "The Dark Knight", "release_year": 2008,
                "genres": ["Drama", "Action", "Crime", "Thriller"], "vote_average": 8.2,
                "poster_url": "https://image.tmdb.org/t/p/w500/...jpg" }],
  "suggestions": []
}
```

With no match, `results` is empty and `suggestions` holds close titles ("did you mean").

### `GET /movies/{tmdb_id}`

Full details: everything in a list item plus `overview`, `tagline`, `runtime`,
`original_language`, `cast[{name, character}]`, `directors`, `writers`,
`production_companies`, `keywords`, `vote_count`, `rating_mean` / `rating_count`
(MovieLens), and `backdrop_url`.

### `GET /recommendations/{strategy}/{tmdb_id}?page=1&page_size=10`

`strategy` is `content`, `collaborative` or `hybrid`.

```json
{
  "strategy": "hybrid",
  "source": { "tmdb_id": 155, "title": "The Dark Knight", "...": "..." },
  "fallback": null,
  "results": [{ "tmdb_id": 272, "title": "Batman Begins", "score": 0.6712, "poster_url": "...", "...": "..." }],
  "pagination": { "page": 1, "page_size": 10, "total": 100, "has_next": true }
}
```

- `collaborative` returns `404 NOT_ENOUGH_RATINGS` for movies with too few ratings.
- `hybrid` then falls back to content-based and sets `"fallback": "content"`.

### `GET /recommendations/for-movies?ids=862,12,9806&page=1`

Recommendations for someone who loves all of the given movies (1-10 TMDB ids,
comma-separated). Used by the website's *Picks for you* tab. The response has
`"strategy": "favourites"` and a `sources` list instead of `source`; the chosen
movies never appear in the results. Unknown ids give `404 MOVIE_NOT_FOUND`.

### `GET /recommendations/popular?genre=Animation&page=1`

Top movies by weighted MovieLens rating; `genre` is optional (see `/genres`).

### `GET /genres`

List of genre names.

### `GET /users/sample?limit=8`

A few MovieLens user ids that exist in the model, for trying the personalised endpoints (not used by the website).

### `GET /users/{user_id}`

`{ user_id, ratings_count, favourites: [movie + score (their star rating)] }`, or `404 USER_NOT_FOUND`.

### `GET /users/{user_id}/recommendations?page=1`

Personalised recommendations. For an unknown user: popular movies with `"fallback": "popular"`.
