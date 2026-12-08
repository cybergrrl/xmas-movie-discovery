# How it works

Commands for everything below: [README.md](README.md).

## Overview

The database is **`build database/films.json`**: one entry per film, with its TMDB details, its Letterboxd rating and my own genres. The website's film pages are made from it.

Films reach the database in two ways:

1. **The base run** (7 December 2026) built the original database of 2,198 films from hand-picked Letterboxd Christmas lists, grouped by theme. It does not need repeating: its results are stored in `build database/output/` and read by every build.
2. **The add-films app** (`add_films.py`) is meant to be used from now on to add new films. It stores what it adds in `build database/additions.json`.

`build_database.py` combines the base run's files in `output/` (one `<theme>.json` per theme, plus `tmdb.json`) and the app's `additions.json` into `films.json`.

Finally, `create_markdown.py` turns `films.json` into one md file per film. The md files are pages for a zola web app and can be copied into that site's repo.



## Adding films: the app

A local web page at `http://127.0.0.1:8000`, started with `python add_films.py` in `build database/`. It uses the same fetch functions as the base run's scripts. It expects links to Letterboxd lists or films.

It allows adding films to the database and adding my custom genres.

### 1. Input

One or more Letterboxd addresses, one per line: film pages (`/film/…`) or lists (`/list/…`). Genres ticked here are pre-ticked on every film of the batch.

### 2. Letterboxd fetching

- **A list**: the app reads the list pages (100 films per page) for each film's Letterboxd address and title.
- **Each film**: if its Letterboxd address is already in `films.json` or `additions.json`, the app uses the stored data. Otherwise it opens the film's Letterboxd page to fetch the ratings and the TMDB type and ID.

### 3. TMDB fetching

For each new film, the app fetches the TMDB details: title, year, directors, top 10 cast and total cast count, genres, runtime, countries, languages, description, studios, poster and TMDB rating.

### 4. Review

The page shows:

- each pasted address with its number of films, and a red box with any request problems during the fetch (see [Timings and fetch problems](#timings-and-fetch-problems))
- one card per film with film details and poster. Films are listed in this order:
  1. films that cannot be added: no TMDB ID, not found on TMDB, or a TMDB error
  2. new films, with a **Keep** box (ticked by default) 
  3. films in `additions.json` but not in the final database file (`films.json`): this should only ever be the case if the build step fails (build step combines saving additions.json and updating the final database)
  4. films already in the database

### 5. Save and build

**Save and build** adds the kept films and ticked genres to `additions.json`, then runs `build_database.py` and `create_markdown.py` and shows their reports on the start page. **Discard all** clears the review.

### Test mode

`python add_films.py --test` works the same, with a yellow banner, but saves and builds in `build database/test-output/`:

- `test-output/additions.json`
- `test-output/films.json`: the real database plus the test additions
- `test-output/markdown files/`

It compares against the real `films.json` and the test `additions.json`. Stopping the app with Ctrl+C deletes all three.

### Genres

My own genres come from eight themes (`THEME_GENRES` in `build_database.py`). The app's checkboxes use the same table.

| Theme | Genre | Theme | Genre |
|---|---|---|---|
| a-christmas-carol | A Christmas Carol | musical | Musical |
| global | Global | oldies | Oldies |
| hallmark | Hallmark | queer | Queer |
| hanukkah | Hanukkah | royal-christmas | Royal Christmas |

The base run's other themes (such as horror or family) add no genre: TMDB decides those.

## Timings and fetch problems

Both fetchers wait before every request. The waits are set at the top of each script:

| Site | Setting | Current value |
|---|---|---|
| Letterboxd | `DELAY_SECONDS` in `build database/fetch_letterboxd_lists.py` | 0.3 seconds |
| TMDB | `DELAY_SECONDS` in `build database/fetch_tmdb.py` | 0.05 seconds |

With these values, a list of about 130 new films takes about 2 minutes in the app. The app reads the settings when it starts, so restart it after a change.

When a request fails:

| Answer | Letterboxd | TMDB |
|---|---|---|
| 429 (too many requests) or 5xx (server error) | waits 30, then 60 seconds and tries again, 3 attempts in all | waits as long as TMDB asks, or 10, then 20 seconds, 3 attempts in all |
| 403 (refused) or 404 (not found) | skips the page | 404: film marked "Not found on TMDB" |

The app lists every 429, 403, 404 and "giving up" line in a red box when the fetch finishes. Films whose Letterboxd page was skipped show as "No TMDB ID, or Letterboxd refused the page".

If the red box shows problems:

- **Several 429s from Letterboxd**: raise its `DELAY_SECONDS`, for example to 1 second.
- **Many 403s from Letterboxd**: Letterboxd is refusing pages. Raise `DELAY_SECONDS` to 3 seconds and try again later.
- **429s from TMDB**: raise its `DELAY_SECONDS`, for example to 0.25 seconds.

## Safety checks

**Live check** (app and base run): every app fetch and every base-run script starts with a live check. Letterboxd: one list page (a full page of 100 films, a next-page link and a stated count) plus the Scrooge and Hogfather film pages. TMDB: Scrooge and Hogfather. If the expected data is missing, nothing is fetched; the app shows the problems in a red box.

**Letterboxd lists** (app and base run):

- After the last page, the number of films found must match the list's stated count ("A list of N films"). If it differs, or the grid or the count is missing, the list stops with an error; in the app, its films do not appear.
- If 10 films in a row on a list come back without a TMDB ID, the list stops. A missing rating alone is fine: obscure films often have too few ratings for a Letterboxd average.

**Base run scripts only**:

- `fetch_letterboxd_lists.py` keeps finished themes and writes nothing for the theme in progress when it stops.
- `fetch_tmdb.py` stops after 5 errors in a row and lists the films TMDB could not find.
