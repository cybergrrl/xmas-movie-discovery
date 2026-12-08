"""Combine the Letterboxd theme files, tmdb.json and additions.json into films.json, adding my own genres from the themes."""
import argparse
import json
import sys
from pathlib import Path

from fetch_letterboxd_lists import load_themes
from fetch_tmdb import OUTPUT_DIR, load_tmdb

HERE = Path(__file__).parent
FILMS_FILE = HERE / "films.json"
ADDITIONS_FILE = HERE / "additions.json"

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


def load_additions(path=ADDITIONS_FILE):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def add_additions(letterboxd, additions):
    unmatched = []
    for key, entry in additions.items():
        if key in letterboxd:
            themes = letterboxd[key]["themes"]
            for theme in entry["themes"]:
                if theme not in themes:
                    themes.append(theme)
        elif "tmdb" in entry:
            letterboxd[key] = {
                "letterboxd_url": entry["letterboxd_url"],
                "letterboxd_title": entry["letterboxd_title"],
                "letterboxd_rating": entry["letterboxd_rating"],
                "letterboxd_rating_count": entry["letterboxd_rating_count"],
                "themes": list(entry["themes"]),
            }
        else:
            unmatched.append(key)
    return unmatched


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
    parser = argparse.ArgumentParser(description="Combine theme files, tmdb.json and additions.json into films.json.")
    parser.add_argument("--input", type=Path, default=OUTPUT_DIR, help="folder with the theme files and tmdb.json (default: output/)")
    parser.add_argument("--additions", type=Path, default=ADDITIONS_FILE, help="additions file (default: additions.json)")
    parser.add_argument("--output", type=Path, default=FILMS_FILE, help="database file to write (default: films.json)")
    args = parser.parse_args()

    themes = load_themes(args.input)
    if not themes:
        sys.exit(f"No theme files found in {args.input}.")
    letterboxd = collect_letterboxd(themes)
    additions = load_additions(args.additions)
    unmatched = add_additions(letterboxd, additions)
    tmdb = load_tmdb(args.input / "tmdb.json")
    tmdb.update({key: entry["tmdb"] for key, entry in additions.items() if "tmdb" in entry})

    films = [build_film(key, letterboxd[key], tmdb[key]) for key in letterboxd if key in tmdb]
    films.sort(key=lambda f: ((f["title"] or "").lower(), f["year"] or 0))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(films, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"{len(films)} films written to {args.output}.")
    print(f"{len(additions)} entries read from {args.additions}.")
    report("Genres added for films that are not in the database", unmatched)
    report("Left out: not in tmdb.json (not fetched yet, or not found on TMDB)",
           [f"{key} {letterboxd[key]['letterboxd_title']}" for key in letterboxd if key not in tmdb])
    report("No poster", [f"{f['title']} ({f['year']})" for f in films if not f["poster_path"]])
    report("No description", [f"{f['title']} ({f['year']})" for f in films if not f["description"]])
    report("No year", [f"{f['title']} ({f['tmdb_type']}/{f['tmdb_id']})" for f in films if not f["year"]])


if __name__ == "__main__":
    main()
