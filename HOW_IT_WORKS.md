# How it works

Commands for everything below: [README.md](README.md).

## Overview

The database is **`build database/films.json`**: one entry per film, with its TMDB details, its Letterboxd rating and my own genres. The website's film pages are made from it.

Films reach the database in two ways:

1. **The base run** (7 December 2026) built the original database of 2,198 films from hand-picked Letterboxd Christmas lists, grouped by theme. Its results are stored in `build database/output/` and read by every build. It can be re-run once a year to pick up changes to the lists (see [Yearly re-run](#yearly-re-run-optional)).
2. **The add-films app** (`add_films.py`) is meant to be used from now on to add new films. It stores what it adds in `build database/additions.json`.

`build_database.py` combines the base run's files in `output/` (one `<theme>.json` per theme, plus `tmdb.json`) and the app's `additions.json` into `films.json`. These files are the stored data: `films.json` is always remade from them, so any change, such as a refresh, goes into them, followed by a build.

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
  3. films in `additions.json` but not in the final database file (`films.json`): outside test mode, only if the build failed after saving; in test mode, also films saved earlier in the session, because the app checks the real `films.json`
  4. films already in the database

### 5. Save and build

**Save and build** adds the kept films and ticked genres to `additions.json`, then runs `build_database.py` and `create_markdown.py` and shows their reports on the start page. **Discard all** clears the review.

### Test mode

`python add_films.py --test` works the same for adding and refreshing, with a yellow banner. On start it copies the stored data into `build database/test-output/`, and saves, refreshes and builds there:

- `test-output/output/`: copy of the theme files and `tmdb.json`
- `test-output/additions.json`: copy of `additions.json`, plus the test additions
- `test-output/films.json`: the real database plus the test changes
- `test-output/markdown files/`

New films are compared against the real `films.json` and the test `additions.json`. Stopping the app with Ctrl+C deletes all four.

### Genres

My own genres come from eight themes (`THEME_GENRES` in `build_database.py`). The app's checkboxes use the same table.

| Theme | Genre | Theme | Genre |
|---|---|---|---|
| a-christmas-carol | A Christmas Carol | musical | Musical |
| global | Global | oldies | Oldies |
| hallmark | Hallmark | queer | Queer |
| hanukkah | Hanukkah | royal-christmas | Royal Christmas |

The base run's other themes (such as horror or family) add no genre: TMDB decides those.

## Refreshing films: the Refresh tab

The app's second tab fetches the Letterboxd and TMDB data of every film again and updates it in the stored files, then builds.

| Data | Updated in |
|---|---|
| Letterboxd rating and number of ratings | every copy of the film in the theme files in `output/` (a film on several themes' lists has one copy per theme file), and its entry in `additions.json` |
| TMDB details | `output/tmdb.json`, or the `tmdb` block of the film's entry in `additions.json` |

Genres stay as they are.

- **Order:** each film fully refreshed gets a `refreshed` date in its stored entries. Films refreshed longest ago go first, and films never refreshed before all others.
- **Number of films:** an empty field refreshes every film, about 1 second per film (about 40 minutes for 2,300 films). A number refreshes only that many, from the front of the order. A run that stopped carries on where it left off next time.
- **Saving:** progress is saved every 50 films and at the end.
- **Moved films:** each film is stored under the TMDB type and ID that its Letterboxd page links to (`movie/13765`). If the page now links to a different TMDB entry, for example because TMDB deleted a duplicate entry, the film is moved to the new key in the theme files, `tmdb.json` and `additions.json`, with its genres, and listed in the report under "Moved". Its web page keeps its file name, which comes from the Letterboxd address.
- **Problems:** if Letterboxd refuses the page, or TMDB fails or does not have the film (under its old or its new key), whatever could not be fetched keeps its old values and is listed in the report. The film gets no `refreshed` date, so it is first in line next time.
- **Stopping:** after 10 Letterboxd failures or 5 TMDB errors in a row, the refresh stops and saves what it has, without building.

## Yearly re-run (optional)

Re-running the base run picks up films added to or removed from the hand-picked lists. Commit first, so `git diff` shows what changed and the old state can be restored. Then, in `build database/`:

1. `python fetch_letterboxd_lists.py`: rewrites every `output/<theme>.json` from the lists as they are now, with current ratings and TMDB links (about 35 minutes).
2. `python fetch_tmdb.py`: fetches TMDB details for films not yet in `tmdb.json` (a few minutes).
3. `python build_database.py`, then `create_markdown.py`, or **Refresh and build** in the app.

Effects:

- New films on the lists are added. Without step 2 the build leaves them out and lists them as "not in tmdb.json".
- Films removed from the lists drop out of `films.json`. Their pages stay on the site until deleted by hand. Extra genres given to them in the app stay in `additions.json` and are listed by the build as "Genres added for films that are not in the database".
- A film added with the app that is now on a theme list becomes one film with the genres of both. Its TMDB details are then stored in `tmdb.json` and `additions.json`; the build and the refresh use the copy in `additions.json`.
- The `refreshed` dates in the theme files are cleared, so the next refresh starts with those films.
- Films whose Letterboxd page links to a new TMDB entry are stored under the new key.

## Timings and fetch problems

Both fetchers wait before every request. The waits are set at the top of each script:

| Site | Setting | Current value |
|---|---|---|
| Letterboxd | `DELAY_SECONDS` in `build database/fetch_letterboxd_lists.py` | 0.3 seconds |
| TMDB | `DELAY_SECONDS` in `build database/fetch_tmdb.py` | 0.05 seconds |

With these values, a list of about 130 new films takes about 2 minutes in the app, and refreshing takes about 1 second per film. The app reads the settings when it starts, so restart it after a change.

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

**Live check** (app and base run): every app fetch and refresh, and every base-run script, starts with a live check. Letterboxd: one list page (a full page of 100 films, a next-page link and a stated count) plus the Scrooge and Hogfather film pages. TMDB: Scrooge and Hogfather. If the expected data is missing, nothing is fetched; the app shows the problems in a red box.

**Letterboxd lists** (app and base run):

- After the last page, the number of films found must match the list's stated count ("A list of N films"). If it differs, or the grid or the count is missing, the list stops with an error; in the app, its films do not appear.
- If 10 films in a row on a list come back without a TMDB ID, the list stops. A missing rating alone is fine: obscure films often have too few ratings for a Letterboxd average.

**Base run scripts only**:

- `fetch_letterboxd_lists.py` keeps finished themes and writes nothing for the theme in progress when it stops.
- `fetch_tmdb.py` stops after 5 errors in a row and lists the films TMDB could not find.
