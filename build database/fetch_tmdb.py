"""Fetch film details from TMDB for every film found on Letterboxd and store them in output/tmdb.json."""
import argparse
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

import requests
from dotenv import load_dotenv

from fetch_letterboxd_lists import load_themes

API_URL = "https://api.themoviedb.org/3"
HERE = Path(__file__).parent
OUTPUT_DIR = HERE / "output"
TMDB_FILE = OUTPUT_DIR / "tmdb.json"
DELAY_SECONDS = 0.05
TOP_CAST = 10
SAVE_EVERY = 50
MAX_ERRORS_IN_A_ROW = 5

CHECK_TITLES = {
    "movie/13765": {"title": "Scrooge", "year": 1970, "director": "Ronald Neame"},
    "tv/4475": {"title": "Hogfather", "year": 2006, "director": "Vadim Jean"},
}

load_dotenv(HERE / ".env")
session = requests.Session()
languages = {}


class TmdbProblem(Exception):
    pass


def ensure_ready():
    if "Authorization" not in session.headers:
        if not os.getenv("TMDB_API_KEY"):
            raise TmdbProblem(f"No TMDB_API_KEY found. Put it in {HERE / '.env'}.")
        session.headers.update({"Authorization": f"Bearer {os.environ['TMDB_API_KEY']}"})
    if not languages:
        languages.update({lang["iso_639_1"]: lang["english_name"]
                          for lang in get_json("/configuration/languages")})


def get_json(path, params=None):
    for attempt in range(3):
        time.sleep(DELAY_SECONDS)
        response = session.get(API_URL + path, params=params, timeout=30)
        if response.status_code == 200:
            return response.json()
        if response.status_code == 404:
            return None
        if response.status_code == 401:
            raise TmdbProblem("TMDB refused the API key (401). Check TMDB_API_KEY in .env: it must be the long Read Access Token.")
        if response.status_code in (429, 500, 502, 503, 504):
            wait = int(response.headers.get("Retry-After", 10 * (attempt + 1)))
            print(f"  {response.status_code} for {path}, waiting {wait}s")
            time.sleep(wait)
            continue
        raise TmdbProblem(f"{response.status_code} for {path}: {response.text[:200]}")
    raise TmdbProblem(f"giving up on {path} after 3 attempts")


def parse_title(kind, data):
    if kind == "movie":
        credits = data.get("credits", {})
        directors = [c["name"] for c in credits.get("crew", []) if c.get("job") == "Director"]
        cast = [c["name"] for c in sorted(credits.get("cast", []), key=lambda c: c.get("order", 0))]
        release_date = data.get("release_date") or None
        runtime = data.get("runtime") or None
        title = data.get("title")
    else:
        credits = data.get("aggregate_credits", {})
        directors = [c["name"] for c in credits.get("crew", [])
                     if any(job.get("job") == "Director" for job in c.get("jobs", []))]
        cast = [c["name"] for c in sorted(credits.get("cast", []), key=lambda c: c.get("order", 0))]
        release_date = data.get("first_air_date") or None
        episode_length = (data.get("episode_run_time") or [None])[0] \
            or (data.get("last_episode_to_air") or {}).get("runtime")
        episodes = data.get("number_of_episodes")
        runtime = episode_length * episodes if episode_length and episodes else episode_length
        title = data.get("name")

    return {
        "title": title,
        "original_title": data.get("original_title") or data.get("original_name"),
        "release_date": release_date,
        "year": int(release_date[:4]) if release_date else None,
        "directors": list(dict.fromkeys(directors)),
        "cast": cast[:TOP_CAST],
        "cast_count": len(cast),
        "genres": [g["name"] for g in data.get("genres", [])],
        "runtime": runtime,
        "countries": [c["name"] for c in data.get("production_countries", [])],
        "original_language": languages.get(data.get("original_language"), data.get("original_language")),
        "spoken_languages": [lang["english_name"] for lang in data.get("spoken_languages", [])],
        "description": data.get("overview") or None,
        "studios": [c["name"] for c in data.get("production_companies", [])],
        "poster_path": data.get("poster_path"),
        "tmdb_rating": data.get("vote_average"),
        "tmdb_vote_count": data.get("vote_count"),
        "fetched": date.today().isoformat(),
    }


def fetch_title(key):
    ensure_ready()
    kind, tmdb_id = key.split("/")
    extra = "credits" if kind == "movie" else "aggregate_credits"
    data = get_json(f"/{kind}/{tmdb_id}", {"append_to_response": extra})
    return parse_title(kind, data) if data else None


def live_check():
    print("Live check: is TMDB still giving us what we need?")
    problems = []
    for key, expected in CHECK_TITLES.items():
        film = fetch_title(key)
        if film is None:
            problems.append(f"{key}: not found")
            continue
        for field in ("title", "year"):
            if film[field] != expected[field]:
                problems.append(f"{key}: expected {field} {expected[field]!r}, found {film[field]!r}")
        if expected["director"] not in film["directors"]:
            problems.append(f"{key}: director {expected['director']} not found")
        for field in ("cast", "genres", "countries", "description", "poster_path", "runtime"):
            if not film[field]:
                problems.append(f"{key}: no {field}")
    if problems:
        raise TmdbProblem("Live check failed:\n  " + "\n  ".join(problems))
    print("Live check passed.\n")


def keys_from_letterboxd_output():
    keys = {}
    for films in load_themes().values():
        for film in films:
            if film.get("tmdb_id") and film.get("tmdb_type"):
                keys.setdefault(f"{film['tmdb_type']}/{film['tmdb_id']}", film.get("title"))
    return keys


def load_tmdb(path=TMDB_FILE):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_tmdb(results):
    ordered = dict(sorted(results.items()))
    TMDB_FILE.write_text(json.dumps(ordered, indent=2, ensure_ascii=False), encoding="utf-8")


def fetch_missing(keys, refresh=False, limit=None):
    results = load_tmdb()
    to_fetch = [key for key in keys if refresh or key not in results]
    if limit:
        to_fetch = to_fetch[:limit]
    print(f"{len(keys)} films wanted, {len(to_fetch)} to fetch.")

    not_found = []
    errors_in_a_row = 0
    for number, key in enumerate(to_fetch, 1):
        try:
            film = fetch_title(key)
            errors_in_a_row = 0
        except TmdbProblem as problem:
            errors_in_a_row += 1
            print(f"  {key}: {problem}")
            if errors_in_a_row >= MAX_ERRORS_IN_A_ROW:
                save_tmdb(results)
                raise TmdbProblem(f"{errors_in_a_row} errors in a row; last: {problem}")
            continue
        if film is None:
            not_found.append(f"{key} ({keys[key]})")
        else:
            results[key] = film
            print(f"  [{number}/{len(to_fetch)}] {key} {film['title']} ({film['year']})")
        if number % SAVE_EVERY == 0:
            save_tmdb(results)
    save_tmdb(results)
    print(f"{len(results)} films in {TMDB_FILE}.")
    return not_found


def main():
    parser = argparse.ArgumentParser(description="Fetch film data from TMDB.")
    parser.add_argument("--ids", nargs="+", help="TMDB titles as type/id, e.g. movie/13765 tv/4475")
    parser.add_argument("--limit", type=int, help="only the first N films to fetch, for testing")
    parser.add_argument("--refresh", action="store_true", help="fetch films again even if already stored")
    parser.add_argument("--check-only", action="store_true", help="run the live check and stop")
    args = parser.parse_args()

    try:
        live_check()
        if args.check_only:
            return
        keys = {key: key for key in args.ids} if args.ids else keys_from_letterboxd_output()
        not_found = fetch_missing(keys, args.refresh, args.limit)
        print("\nDone.")
        if not_found:
            print(f"Not found on TMDB ({len(not_found)}):\n  " + "\n  ".join(not_found))
    except TmdbProblem as problem:
        sys.exit(f"\nSTOPPED. {problem}")


if __name__ == "__main__":
    main()
