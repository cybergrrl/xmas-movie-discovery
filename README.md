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

TMDB API Read Access Token (the long one) in `build database/.env`:

```
TMDB_API_KEY=your_token
```

## Run

Three steps to be run in order:

```sh
cd "build database"
python fetch_letterboxd_lists.py    # films, ratings and TMDB IDs from my Letterboxd lists (about 2 hours)
python fetch_tmdb.py                # film details from TMDB (about 10 minutes)
python build_database.py            # combines everything into films.json (seconds)
```

To create the files for use on the website:

```sh
cd "../create web files"
python create_markdown.py "../build database/films.json"   # one page per film in markdown files/
```

Then copy the pages into the site's content folder.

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
python fetch_tmdb.py --refresh                      # fetch all TMDB details again
```

For more details see: [HOW_IT_WORKS.md](HOW_IT_WORKS.md) 

