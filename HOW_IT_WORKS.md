# How it works

How to run everything: [README.md](README.md).

| Folder | What it does |
|---|---|
| `build database/` | Fetches film data from Letterboxd and TMDB, adds my own genres and combines it all into `films.json` |
| `create web files/` | Turns `films.json` into one markdown page per film |

## 1. Letterboxd lists: `fetch_letterboxd_lists.py`

- **Input**: `input/<theme>.txt`, a hand-picked set of Letterboxd Christmas lists, one URL per line. 
- For every film on those lists it opens the film's Letterboxd page and keeps the title, URL, rating, number of ratings, and TMDB type and ID. Letterboxd ratings are used because far more people rate on Letterboxd than on TMDB.
- **Output**: `output/<theme>.json`, one entry per film, with the lists it was on. A film in several themes appears in each theme's file.
- Waits 3 seconds between requests.

**Safety checks**, because Letterboxd changes its pages now and then:

- Every run starts with a **live check** (one list page plus Scrooge and Hogfather). If the expected data is missing, it stops before fetching anything.
- If **10 films in a row** on a list come back without a TMDB ID, it stops. A missing rating alone is fine: obscure films often have too few ratings for a Letterboxd average. Finished themes are kept; the theme in progress is not written.

## 2. TMDB: `fetch_tmdb.py`

- Fetches every unique film from the theme files: title, year, directors, top 10 cast (in billing order, plus the total cast count), genres, runtime, countries, languages, description, studios, poster, TMDB rating.
- **Output**: `output/tmdb.json`, each film once, keyed by type and ID (`"movie/13765"`, `"tv/4475"`). TMDB numbers films and TV separately, so the type is always part of the key.
- Films already in `tmdb.json` are skipped, so a second run only fetches new films. `--refresh` fetches everything again: worth doing once a season, as new films gain posters and details over time. Progress is saved every 50 films.
- Safety: a live check (Scrooge and Hogfather) first, and a stop after 5 errors in a row. Films TMDB cannot find are listed at the end.

## 3. Building the database: `build_database.py`

Combines the theme files and `tmdb.json` into **`films.json`**, the database the pages are built from. Offline and quick: run it again after any fetch.

- One entry per film: the TMDB details plus Letterboxd URL, rating and number of ratings, and the themes the film was on.
- **Genres**: TMDB's genres, plus my own for these themes (TMDB has no such genres):

  | Theme | Genre | Theme | Genre |
  |---|---|---|---|
  | a-christmas-carol | A Christmas Carol | musical | Musical |
  | global | Global | oldies | Oldies |
  | hallmark | Hallmark | queer | Queer |
  | hanukkah | Hanukkah | royal-christmas | Royal Christmas |

  The other themes add no genre: TMDB decides those.
- Ends with a report: films missing from `tmdb.json`, and films without a poster, description or year.

## 4. Web files: `create_markdown.py`

Writes one markdown page per film in `films.json` to `create web files/markdown files/`, for the site's `content/projects/xmas-movie-discovery/films/` folder.

