# Edge cases

Every unusual situation we know of, what the system does in each one, and the
automated test that proves it. The ids (S1, G4, C6...) appear in the test names,
so you can search the code for them.

**Status key:** ✅ handled and tested automatically · 🔎 checked by hand in the
browser · ⚠️ known limitation (not handled; explained at the end).

Where the tests live:

| Part | Test file | Tests |
|---|---|---|
| Data pipeline | `ml-service/tests/test_pipeline.py` | 18 |
| Recommendation service | `ml-service/tests/test_edge_cases.py`, `test_api.py`, `test_catalog.py`, `test_evaluation.py` | 99 |
| API gateway | `api-gateway/tests/edge.test.js`, `app.test.js` | 71 |
| Website | `client/src/test/edge.test.jsx`, `App.test.jsx`, `noir.test.jsx`, `address.test.jsx` | 39 |
| Real browser | `client/e2e/site.spec.js` (Playwright; needs the site running) | 4 |

Run them all with `npm test` from the repo root.

---

## 1. Data pipeline (building the movie data)

| Id | Situation | What happens | |
|---|---|---|---|
| D1 | TMDB is missing a movie's cast, keywords, poster or runtime | Saved as empty / unknown; nothing crashes | ✅ |
| D2 | A movie has no English title | The original title is used instead | ✅ |
| D3 | The same writer is credited twice (e.g. "Screenplay" and "Writer") | Listed once | ✅ |
| D4 | Cast arrives out of billing order | Sorted by billing, top 10 kept | ✅ |
| D5 | The download is interrupted halfway (power cut, Ctrl+C) | Run it again: it skips movies already saved and ignores a half-written last line | ✅ |
| D6 | TMDB says "too many requests" (429) or has a server error (5xx) | Waits (as long as TMDB asks, or 2, 4, 8... seconds) and retries, up to 6 times | ✅ |
| D7 | A movie keeps failing | Skipped, logged, and counted in `snapshot.json` (`failed`) | ✅ |
| D8 | A movie id no longer exists on TMDB (404) | Skipped at once, no retries | ✅ |
| D9 | The API key is wrong (401) | Stops immediately with "Check TMDB_API_KEY" | ✅ |
| D10 | No API key at all | Stops with a message saying to put it in `.env` | ✅ |
| D11 | An error message would contain the URL | The key is never included in logs or errors | ✅ |
| D12 | The snapshot file has a blank or broken line | That line is skipped with a warning | ✅ |
| D13 | The snapshot file doesn't exist | Stops with "run `pipeline.fetch_tmdb` first" | ✅ |
| D14 | Adult titles | Removed | ✅ |
| D15 | Announced or in-production films, or a release date in the future | Removed | ✅ |
| D16 | Missing or broken release date | Removed (year is required) | ✅ |
| D17 | No overview, or no title | Removed (nothing to compare on) | ✅ |
| D18 | Short films (under 40 minutes, e.g. Pixar shorts) | Removed; exactly 40 minutes or unknown length is kept | ✅ |
| D19 | The same movie id appears twice | The last copy is kept | ✅ |
| D20 | Runtime recorded as 0 | Treated as unknown | ✅ |
| D21 | Movies with equal vote counts | Always the same order (by id), so rebuilds are identical | ✅ |
| D22 | Multi-word names ("Science Fiction", "Sam Mendes") | Joined into one word, so "Sam" alone doesn't match other Sams | ✅ |
| D23 | "Top rated": a film with 5 votes averaging 9.5 vs one with 30,000 averaging 8.5 | The 30,000-vote film ranks higher (weighted rating) | ✅ |
| D24 | Films newer than the ratings data (after Oct 2023) | Still ranked in "Top rated" (uses TMDB votes); no "fans gave it" line | ✅ |
| D25 | People with few ratings, movies with few raters | Left out of the "Fans also liked" model (thresholds 500 and 50) | ✅ |
| D26 | Half-star ratings (3.5 ★) | Stored exactly (as 7 half-stars) | ✅ |
| D27 | Films full of everyday words ("life", "love", "family") matching everything | TF-IDF weighting: the worst such film went from 7.5% of all top-10 lists to under 1% (test R12 fails above 3%) | ✅ |
| D28 | The same person rates the same film twice (e.g. two MovieLens ids for one TMDB film) | One rating kept (the last), never added together; the build stops if ratings were merged | ✅ |

## 2. Recommendation service (Python)

### Search

| Id | Situation | What happens | |
|---|---|---|---|
| S1 | Search for only spaces, punctuation or an emoji | Empty result, no error | ✅ |
| S2 | Empty search, or more than 100 characters | Rejected as invalid; exactly 100 is fine | ✅ |
| S3 | Accents or punctuation: "amelie", "wall-e", "WALL·E" | Found ("Amélie", "WALL·E") | ✅ 🔎 |
| S4 | Searching by the original-language title, in any script ("千と千尋") | Found ("Spirited Away") | ✅ 🔎 |
| S5 | Two different films with the same title ("The Lion King" 1994 and 2019) | Both listed, each with its year | ✅ |
| S6 | Titles that are numbers ("2001") | Found | ✅ |
| S7 | Hostile text (`<script>`, SQL, `../`) | Treated as ordinary text; nothing is run | ✅ |
| S8 | Asking for 0 or more than 25 results | Rejected; 1-25 allowed | ✅ |
| S9 | A short exact title vs longer popular titles containing it ("Up") | The exact title comes first | ✅ |
| S10 | A typo ("avatr", "intrstellar") | No results, plus "Did you mean...?" suggestions | ✅ 🔎 |
| S11 | Upper/lower case, partial titles ("dark KNIGHT") | Found | ✅ |

### Movies

| Id | Situation | What happens | |
|---|---|---|---|
| M1 | Movie id 0, negative, enormous, text or a decimal | "Not found" or "invalid", never a crash | ✅ |
| M2 | A 2025-26 film with no fan ratings | Details shown; no "fans gave it" line | ✅ |
| M3 | A film with no backdrop or poster image | `null`, never a broken link; the site shows a 🎬 placeholder | ✅ |
| M4 | Image links | Point at TMDB's image server; no API key needed | ✅ 🔎 |

### Recommendations

| Id | Situation | What happens | |
|---|---|---|---|
| R1 | Page 0, page 101, page size 0 or 51, page "x" | Rejected as invalid | ✅ |
| R2 | A page past the end | Empty list, "no next page"; not an error | ✅ |
| R3 | The last page | Says there is no next page | ✅ |
| R4 | Paging through all 10 pages | No movie appears twice; the chosen movie never appears | ✅ |
| R5 | Method name in the wrong case ("HYBRID") | Rejected | ✅ |
| R6 | "Fans also liked" for a film too new or too obscure | Clear "not enough ratings" error; "Best picks" falls back to story & cast and says so | ✅ 🔎 |
| R7 | The same request twice | Exactly the same answer | ✅ |
| R8 | A movie with no words the model knows | Empty list, no error, no `NaN` | ✅ |
| R9 | Scores on different scales, or all zero | Each list is divided by its own best score (best = 1); all-zero lists stay zero (no division by zero) | ✅ |
| R10 | Blockbusters rated by almost everyone | Ratings are measured against each person's average, so they don't look similar to everything (Titanic + The Notebook get romances) | ✅ |
| R11 | Sequels with near-identical descriptions | Can't take over the whole list (at most 4 of the top 10 Batman films for The Dark Knight) | ✅ |
| R12 | One film showing up in almost every list (a "hub") | No film may appear in more than 3% of 600 random top-10 lists | ✅ |

### Favourites ("My memoir")

| Id | Situation | What happens | |
|---|---|---|---|
| F1 | Just one favourite | Works | ✅ |
| F2 | 10 favourites / 11 favourites | Allowed / rejected | ✅ |
| F3 | The same movie listed twice | Counted once | ✅ |
| F4 | The same favourites in a different order | Same results | ✅ |
| F5 | Some favourites no longer exist (dropped in a data refresh) | Skipped and listed in `ignored_ids`; the rest still work | ✅ 🔎 |
| F6 | None of the favourites exist | "Movie not found" | ✅ |
| F7 | Malformed lists ("", ",", "862,", "862, 12", "862;12", "-1") | Rejected | ✅ |
| F8 | Favourites that are all too new for fan ratings | Story & cast only, flagged as a fallback | ✅ |

### Top rated

| Id | Situation | What happens | |
|---|---|---|---|
| P1 | Genre in any case, with spaces ("SCIENCE fiction") | Works | ✅ |
| P2 | A genre that doesn't exist | Clear "unknown genre" error | ✅ |
| P3 | Films newer than the ratings data | Can rank (every movie has a score) | ✅ |
| P4 | A page past the end | Empty list | ✅ |

### MovieLens users (API only; not used by the website)

| Id | Situation | What happens | |
|---|---|---|---|
| U1 | User 0, negative or unknown | Top-rated movies, flagged as a fallback | ✅ |
| U2 | Someone with nothing to go on (no movie rated 3.5★ or more) | Top-rated movies, flagged as a fallback | ✅ |
| U3 | Asking for 0 or more than 50 sample users | Rejected | ✅ |

### Errors and operations

| Id | Situation | What happens | |
|---|---|---|---|
| E1 | A bug crashes a request | Standard JSON error "Something went wrong"; details only in the log | ✅ |
| E2 | Wrong HTTP method (POST instead of GET) | Standard JSON error (405) | ✅ |
| E3 | Following one request through the logs | The `x-request-id` is kept and returned | ✅ |
| E3b | A caller sends a huge or odd request id (10,000 characters, spaces, quotes, non-English letters) | Replaced with a fresh id, so logs stay clean | ✅ |
| E4 | A setting has a bad value (`HYBRID_CONTENT_WEIGHT=abc` or `=2`) | Refuses to start, naming the setting and the allowed range | ✅ |
| E5 | A setting is blank | The default is used | ✅ |
| E6 | Model files are missing | Refuses to start, saying which files and how to rebuild them | ✅ |
| E7 | An unknown URL | Standard JSON 404 | ✅ |

## 3. API gateway (Node)

| Id | Situation | What happens | |
|---|---|---|---|
| G1 | Movie id 0, -1, 1.5, "abc", 1e30, 2147483648, a space | Rejected (400) before reaching the recommendation service; 2147483647 is accepted | ✅ |
| G2 | Bad paging, or the same parameter twice (`?page=1&page=2`) | Rejected; defaults (page 1, 10 per page) filled in; unknown parameters dropped | ✅ |
| G3 | Search text missing, only spaces, over 100 characters; limit over 25 | Rejected; spaces around the text are trimmed; `& # ? / ..` are safely encoded when passed on | ✅ |
| G4 | Favourites list "", "0", "01", "1,", ",1", "1,,2", "1, 2", 11 digits, 11 ids | Rejected; 10 ids accepted | ✅ |
| G5 | Unknown method name; genre with spaces around it; genre over 40 characters | Rejected / trimmed / rejected | ✅ |
| G6a | The recommendation service says "not found" | Passed on with its own code | ✅ |
| G6b | The recommendation service crashes (500) | 502 "ML_SERVICE_ERROR" | ✅ |
| G6c | It replies with something that isn't JSON (e.g. a proxy error page) | Treated as an error, never as empty data | ✅ |
| G6d | It is too slow (over 5 s) | 504 "ML_SERVICE_TIMEOUT" | ✅ |
| G6e | It is not running | One retry, then 503 "ML_SERVICE_UNAVAILABLE"; `/health` says "degraded" | ✅ |
| G6f | A failure happened a moment ago | Failures are never cached: the next request tries again | ✅ |
| G6g | Two different pages of the same list | Cached separately | ✅ |
| G6h | Cached answers get old | Expire after 10 minutes (configurable) | ✅ |
| G6i | Many identical requests at the same moment | One call to the recommendation service, shared by all | ✅ |
| G6j | Health checks | Never cached, never rate-limited | ✅ |
| G7a | A bug in the gateway | Generic 500 with a request id; no internal details shown | ✅ |
| G7b | Unknown route, `/api/v2`, or POST to a GET route | JSON 404 | ✅ |
| G7c | Browser security | Security headers set (CSP, nosniff...), "X-Powered-By" hidden | ✅ |
| G7d | A website at another address calls the API | Blocked by the browser (CORS allows only the configured site) | ✅ |
| G7e | Someone floods the API | 120 requests a minute per address, then 429 with "retry after" headers | ✅ |
| G7f | A caller sends a huge or odd `x-request-id` | Only ids of 1-128 letters, digits and `. _ : -` are reused and forwarded; others get a fresh UUID | ✅ |
| G8 | A gateway setting is wrong (`RATE_LIMIT_MAX=abc`, port 70000, a bad URL or log level) | Refuses to start, naming the setting and the allowed values; blank means default; Python's log level names are accepted | ✅ |

## 4. Website (React)

| Id | Situation | What the visitor sees | |
|---|---|---|---|
| C1 | No internet, or the server is down | "We can't reach the server right now..." | ✅ |
| C2 | A server error | "Something went wrong on our side", never technical text or codes | ✅ |
| C3 | Too many requests, or a non-JSON error page | "You're going a little fast!" / "Something went wrong" | ✅ |
| C4 | The saved favourites list is corrupted (not JSON, wrong shape, bad ids, duplicates, over 10) | Broken entries ignored; up to 10 valid ones kept | ✅ 🔎 |
| C5 | Adding a movie that's already in the list | "Toy Story is already in your list." | ✅ |
| C6 | Saved favourites that no longer exist | Removed with a note: "... is no longer available, so we removed it." | ✅ 🔎 |
| C7 | None of the saved favourites exist | A message and a "Start a new list" button | ✅ |
| C8 | 10 favourites already | The search box is replaced by "That's the maximum of 10 movies" | ✅ |
| C9 | The browser won't save anything (private mode, storage full) | Everything still works; the list just isn't remembered | ✅ |
| C10 | A typo in the search | "We couldn't find ... Did you mean ...?" with clickable suggestions | ✅ 🔎 |
| C11 | Typing more than 100 characters | The box stops at 100 | ✅ |
| C12 | Pressing "Find movies" with nothing typed | Nothing happens; no error | ✅ |
| C13 | Typing fast (an old, slow answer arrives after a newer one) | Old requests are cancelled; only the newest answer is shown | ✅ |
| C13b | The moment between typing and the search starting | Shows "Searching..." (no flash of "couldn't find") | ✅ |
| C14 | A movie with no poster, rating or year | A dark placeholder with the title in italics, no ★, no empty "()" | ✅ |
| C15 | An empty list | "No movies found." | ✅ |
| C16 | First / last page | "Previous" / "Show more" disabled | ✅ |
| C17 | Movie details fail to load | Message inside the pop-up; it can still be closed | ✅ |
| C18 | Keyboard only | Arrow keys, Home and End move between tabs and "Show me" options; Escape closes suggestions and the pop-up; only the selected tab is in the Tab order | ✅ |
| C19 | A brand-new film in "Fans also liked" | "Not enough people have rated this movie yet" + a "Show similar story & cast instead" button | ✅ 🔎 |
| C20 | Very narrow screens (down to 263 px) | Nothing sticks out sideways; the paging row wraps | 🔎 |
| C21 | Words like "collaborative", "hybrid", "algorithm" | Never shown anywhere on the page | ✅ |

### Page addresses (Back, refresh, shared links)

| Id | Situation | What happens | |
|---|---|---|---|
| A1 | Any of the site's addresses (`/`, `/movie/155`, `/movie/155?show=fans`, `/memoir`, `/top-rated`) | Opens that screen | ✅ |
| A2 | A broken address (`/movie/abc`, `?show=nonsense`, `/no/such/page`) | The start page, or Best picks for an unknown `show` | ✅ |
| A3 | Moving around and copying the address | Writing an address and reading it back gives the same screen | ✅ |
| A4 | Opening a shared link to a movie | The movie, its suggestions and the chosen kind of suggestions appear | ✅ 🔎 |
| A5 | Clicking tabs, then the browser's Back button | Each tab has its own address; Back returns to the previous screen | ✅ 🔎 |
| A6 | A shared link to a movie that no longer exists | Back to the start page, with "We couldn't find that movie." | ✅ |
| A7 | Refreshing on `/memoir` or `/top-rated` in Docker | nginx serves the website for every unknown path, so the same screen loads (real-browser test) | ✅ 🔎 |
| A8 | The server is busy when a shared link is opened | The visitor stays on the page with a "try again" message (only a missing movie sends them back) | ✅ |

### The black-and-white look

| Id | Situation | What happens | |
|---|---|---|---|
| N1 | The picked film is itself black and white (*Schindler's List*) | No colour is found, so the site stays grey instead of inventing one | ✅ 🔎 |
| N2 | A poster with several colours | The most prominent one wins, at a lightness readable on black; a dark poster (*The Dark Knight*) still gives its colour | ✅ 🔎 |
| N3 | A poster that fails to load, or no poster | No colour; nothing breaks | ✅ |
| N4 | An empty memoir | Every poster is black and white | ✅ |
| N5 | Pressing ♡ on a movie | It joins the memoir, turns to colour, and the whole site gains a fifth of its colour | ✅ |
| N6 | Five or more movies in the memoir | Full colour; the meter said how many were left before that | ✅ |
| N7 | A visitor who turned off animations | Colours change without fades or moving grain | 🔎 |
| N8 | Lists saved before the rename | Still found (the saved name `mrs:favourites` was kept) | ✅ |

## 5. Recommendation quality (the accuracy guard)

| Id | Situation | What happens | |
|---|---|---|---|
| Q0 | Hidden test ratings leaking into the model | Removed from the ratings model before scoring; the fast similarity table matches the service's | ✅ |
| Q1 | A change makes "Fans also liked" no better than popularity | Test fails unless it beats "most rated" by 3+ points and "Top rated" | ✅ |
| Q2 | A method drifts towards random | Test fails unless Best picks and Personal picks are 10x chance, story & cast 1.5x | ✅ |
| Q3 | The blend stops adding variety | Test fails unless more story & cast means more coverage | ✅ |
| Q4 | Fewer people get anything they love | Test fails if hit rates drop (Fans also liked below 90%, Best picks below 70%) | ✅ |

---

## Known limitations (⚠️ not handled)

Being honest about what is *not* covered:

1. **Duplicate MovieLens entries.** When two MovieLens ids point to the same
   TMDB film, only the first one's ratings are used.
2. **"Fans also liked" can't know films after October 2023.** MovieLens 32M
   ends there. These films get "Similar story & cast" instead (R6), and the
   site says so.
3. **Search matches titles, not meaning.** "The movie with the blue aliens"
   won't find *Avatar*.
4. **Pressing Enter before suggestions appear** just opens the list; press
   Enter again to pick the top match.
5. **Caches and rate limits live in memory.** They reset when the gateway
   restarts, and several copies of the gateway wouldn't share them (a shared
   store such as Redis would be needed; see the README, "If it had to grow").
6. **Favourites are stored per browser.** They don't follow you to another
   device; there are no accounts.
7. **Lists stop at 100 results** (10 pages of 10). That's a deliberate limit.
8. **Huge request headers** (over 16 KB) are refused by Node.js itself, with
   a plain-text 431 rather than our JSON error shape.
9. **The memoir doesn't use the movie links yet.** Personal picks (68.2%
   precision@10, see the README, section 16) beat the memoir's method (45.6%), but
   gave less sensible lists from only a few movies. Mixing the two is the
   next step.
