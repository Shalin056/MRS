# API reference

Public base URL: `http://localhost:4000/api/v1` (in development the client reaches it
through the Vite proxy at `http://localhost:5173/api/v1`; with Docker at `http://localhost:8080/api/v1`).

The recommendation service behind the gateway exposes the same paths without the
`/api/v1` prefix, with interactive docs at <http://localhost:8000/docs> while it runs.

## Conventions

- Movies are identified by their **TMDB id** (e.g. `155` = *The Dark Knight*).
- Lists are paged: `page` (1-based, max 100) and `page_size` (1–50, default 10).
  Responses include `pagination: { page, page_size, total, has_next }`.
- Movies in lists carry `poster_url` (a TMDB image URL built from the stored poster path, or `null` if the movie has none). No API key is involved; the browser loads the image straight from TMDB.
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

Every response has an `x-request-id` header; quote it when reporting a problem. You can
send your own (1-128 letters, digits and `. _ : -`) to trace a request; anything else is
replaced with a fresh id.

## Endpoints

### `GET /health` (gateway root, not under `/api/v1`)

`200` with the status of both services and the size of each model, or `503` with
`status: "degraded"` if the recommendation service is down. Never cached or rate limited.

```json
{ "status": "ok", "gateway": "ok",
  "ml_service": { "status": "ok", "version": "2.1.0",
    "models": { "content": { "movies": 10287 }, "collaborative": { "movies": 7658, "users": 10773 }, "popular": { "movies": 10287 } } } }
```

### `GET /movies/search?q=dark knight&limit=8`

Partial, case-, accent- and punctuation-insensitive search over the title and the
original-language title (any script: `千と千尋` finds *Spirited Away*). Best match first:
exact title, then starts-with, then word-starts-with, then contains; ties by vote count.
`q` is 1-100 characters, `limit` 1-25 (default 8). A query with no letters or digits
returns no results.

```json
{
  "query": "dark knight",
  "results": [{ "tmdb_id": 155, "title": "The Dark Knight", "release_year": 2008,
                "genres": ["Drama", "Action", "Crime", "Thriller"], "vote_average": 8.2,
                "poster_url": "https://image.tmdb.org/t/p/w500/...jpg" }],
  "suggestions": []
}
```

With no match, `results` is empty and `suggestions` holds up to 5 close titles ("did you mean").

### `GET /movies/{tmdb_id}`

Full details: everything in a list item plus `overview`, `tagline`, `runtime`,
`original_language`, `cast[{name, character}]`, `directors`, `writers`,
`production_companies`, `keywords`, `vote_count`, `rating_mean` / `rating_count`
(MovieLens; `null` for films newer than its October 2023 cut-off), and `backdrop_url`
(or `null`).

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
movies never appear in the results. Ids that aren't in the catalog (for example a
favourite dropped by a data refresh) are skipped and listed in `ignored_ids`; only if
*none* is known does it return `404 MOVIE_NOT_FOUND`. Order and duplicates don't
change the answer. If none of the movies has enough ratings, `"fallback": "content"`.

```json
{ "strategy": "favourites", "sources": [{ "tmdb_id": 862, "title": "Toy Story", "...": "..." }],
  "ignored_ids": [2147483000], "fallback": null, "results": ["..."], "pagination": { "...": "..." } }
```

### `GET /recommendations/popular?genre=Animation&page=1`

Top movies by weighted TMDB vote average (`v/(v+m)·R + m/(v+m)·C`, m = 1,000), so
recent films rank too. `genre` is optional, any case, and must be one of `/genres`
(otherwise `400 UNKNOWN_GENRE`).

### `GET /genres`

List of genre names.

### `GET /users/sample?limit=8`

A few MovieLens user ids that exist in the model, for trying the personalised endpoints (not used by the website).

### `GET /users/{user_id}`

`{ user_id, ratings_count, favourites: [movie + score (their star rating)] }`, or `404 USER_NOT_FOUND`.

### `GET /users/{user_id}/recommendations?page=1`

Personalised recommendations. For an unknown user: popular movies with `"fallback": "popular"`.
