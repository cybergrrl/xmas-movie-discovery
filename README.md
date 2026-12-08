# Xmas Movie Discovery

Builds a database of Christmas films and turns it into pages for the Zola site. Details: [HOW_IT_WORKS.md](HOW_IT_WORKS.md).

## Setup

Python 3.12.12 in a pyenv virtualenv:

```sh
pyenv install 3.12.12
pyenv virtualenv 3.12.12 xmas-movie-discovery
pyenv local xmas-movie-discovery
pip install -r "build database/requirements.txt"
```

If `pyenv version` doesn't show `xmas-movie-discovery`, run `pyenv shell --unset`.

TMDB API Read Access Token (the long one) in `build database/.env`:

```
TMDB_API_KEY=your_token
```

## Run

The base run was done on 7 December 2026. It can be re-run once a year to pick up changes to the lists: commit first, then run the three steps in order (details: [Yearly re-run](HOW_IT_WORKS.md#yearly-re-run-optional)).

```sh
cd "build database"
python fetch_letterboxd_lists.py    # films, ratings and TMDB IDs from my Letterboxd lists (about 35 minutes)
python fetch_tmdb.py                # film details from TMDB (a few minutes)
python build_database.py            # combines everything into films.json (seconds)
```

To create the files for use on the website:

```sh
cd "../create web files"
python create_markdown.py "../build database/films.json"   # one page per film in markdown files/
```

To copy changed pages into the site's content folder (still in `create web files/`) rsync is recommended to avoid copying existing and unchanged files:

```sh
cd "/Users/scoutb/Documents/scoutaloud/xmas-movie-disco/xmas-movie-discovery/create web files"

rsync -av --checksum --dry-run "markdown files/" ../../../scoutaloud/content/projects/xmas-movie-discovery/films/   # list what would change
rsync -av --checksum "markdown files/" ../../../scoutaloud/content/projects/xmas-movie-discovery/films/             # copy
```

Pages of films no longer in `films.json` stay in the site's folder and need deleting by hand.

## Add new films

```sh
cd "build database"
python add_films.py           # http://127.0.0.1:8000
python add_films.py --test    # same, but saves and builds in test-output/
```

1. Paste Letterboxd film pages or lists, one per line, and tick genres for the whole batch. Each fetch starts with the same live checks as the fetch scripts and stops if they fail.
2. Review: keep or skip new films, and tick genres per film. Films already in the database can only get extra genres.
3. Save and build: adds to `additions.json`, then runs `build_database.py` and `create_markdown.py`.

## Refresh films

In the app's **Refresh films** tab: enter a number of films, or leave it empty for all (about 40 minutes), and click **Refresh and build**. It fetches the Letterboxd ratings and TMDB details again, updates them in `output/` and `additions.json`, then runs `build_database.py` and `create_markdown.py`. Films refreshed longest ago go first.

## Test mode

`python add_films.py --test` copies `output/` and `additions.json` into `test-output/` and adds, refreshes and builds there. Stopping it with Ctrl+C deletes everything it made in `test-output/`.

## Test

```sh
python fetch_letterboxd_lists.py --check-only                                      # is Letterboxd still OK?
python fetch_letterboxd_lists.py input/musical.txt --limit 3 --output test-output  # small real run
python fetch_tmdb.py --check-only                                                  # is TMDB still OK?
python fetch_tmdb.py --limit 5                                                     # small real run
```

## Other options

```sh
python fetch_letterboxd_lists.py input/queer.txt    # one theme
python fetch_tmdb.py --ids movie/13765 tv/4475      # selected films
```

Wait between requests:

- Letterboxd: `DELAY_SECONDS` in `build database/fetch_letterboxd_lists.py` (0.3 seconds)
- TMDB: `DELAY_SECONDS` in `build database/fetch_tmdb.py` (0.05 seconds)

With these settings, a list of about 130 new films takes about 2 minutes in the app, without request problems.

For more details see: [HOW_IT_WORKS.md](HOW_IT_WORKS.md) 

