"""Combine the Letterboxd theme files and tmdb.json into films.json, adding my own genres from the themes."""
import json
import sys
from pathlib import Path

from fetch_letterboxd_lists import load_themes
from fetch_tmdb import load_tmdb

HERE = Path(__file__).parent
FILMS_FILE = HERE / "films.json"

THEME_GENRES = {
    "a-christmas-carol": "A Christmas Carol",
    "global": "Global",
    "hallmark": "Hallmark",
    "hanukkah": "Hanukkah",
    "musical": "Musical",
    "oldies": "Oldies",
    "queer": "Queer",
    "royal-christmas": "Royal Christmas",
}


def collect_letterboxd(themes):
    films = {}
    for theme, theme_films in themes.items():
        for film in theme_films:
            if not film.get("tmdb_id"):
                continue
            key = f"{film['tmdb_type']}/{film['tmdb_id']}"
            entry = films.setdefault(key, {
                "letterboxd_url": film["letterboxd_url"],
                "letterboxd_title": film["title"],
                "letterboxd_rating": film.get("letterboxd_rating"),
                "letterboxd_rating_count": film.get("letterboxd_rating_count"),
                "themes": [],
            })
            if theme not in entry["themes"]:
                entry["themes"].append(theme)
    return films


def build_film(key, letterboxd, tmdb):
    theme_genres = [THEME_GENRES[t] for t in letterboxd["themes"] if t in THEME_GENRES]
    kind, tmdb_id = key.split("/")
    return {
        "tmdb_type": kind,
        "tmdb_id": tmdb_id,
        "title": tmdb["title"],
        "original_title": tmdb["original_title"],
        "year": tmdb["year"],
        "release_date": tmdb["release_date"],
        "directors": tmdb["directors"],
        "cast": tmdb["cast"],
        "cast_count": tmdb["cast_count"],
        "genres": list(dict.fromkeys(tmdb["genres"] + theme_genres)),
        "runtime": tmdb["runtime"],
        "countries": tmdb["countries"],
        "original_language": tmdb["original_language"],
        "spoken_languages": tmdb["spoken_languages"],
        "description": tmdb["description"],
        "studios": tmdb["studios"],
        "poster_path": tmdb["poster_path"],
        "letterboxd_url": letterboxd["letterboxd_url"],
        "letterboxd_rating": letterboxd["letterboxd_rating"],
        "letterboxd_rating_count": letterboxd["letterboxd_rating_count"],
        "tmdb_rating": tmdb["tmdb_rating"],
        "tmdb_vote_count": tmdb["tmdb_vote_count"],
        "themes": letterboxd["themes"],
    }


def report(title, items):
    if items:
        print(f"\n{title} ({len(items)}):")
        for item in items:
            print(f"  {item}")


def main():
    themes = load_themes()
    if not themes:
        sys.exit("No theme files found in output/. Run fetch_letterboxd_lists.py first.")
    letterboxd = collect_letterboxd(themes)
    tmdb = load_tmdb()

    films = [build_film(key, letterboxd[key], tmdb[key]) for key in letterboxd if key in tmdb]
    films.sort(key=lambda f: ((f["title"] or "").lower(), f["year"] or 0))
    FILMS_FILE.write_text(json.dumps(films, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"{len(films)} films written to {FILMS_FILE}.")
    report("Left out: not in tmdb.json (not fetched yet, or not found on TMDB)",
           [f"{key} {letterboxd[key]['letterboxd_title']}" for key in letterboxd if key not in tmdb])
    report("No poster", [f"{f['title']} ({f['year']})" for f in films if not f["poster_path"]])
    report("No description", [f"{f['title']} ({f['year']})" for f in films if not f["description"]])
    report("No year", [f"{f['title']} ({f['tmdb_type']}/{f['tmdb_id']})" for f in films if not f["year"]])


if __name__ == "__main__":
    main()
