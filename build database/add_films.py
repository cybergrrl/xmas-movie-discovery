"""Local web app for adding films from Letterboxd film pages and lists to additions.json, and for refreshing films."""
import argparse
import contextlib
import io
import json
import re
import shutil
import subprocess
import sys
import threading
from datetime import date
from pathlib import Path

from flask import Flask, redirect, render_template, request, url_for

from build_database import ADDITIONS_FILE, FILMS_FILE, THEME_GENRES, load_additions
from fetch_letterboxd_lists import LetterboxdChanged, fetch_film, fetch_list, film_path
from fetch_letterboxd_lists import live_check as letterboxd_live_check
from fetch_tmdb import TmdbProblem, fetch_title
from fetch_tmdb import OUTPUT_DIR
from fetch_tmdb import live_check as tmdb_live_check
from refresh_films import RefreshStopped, last_refreshed, load_stored, refresh, refresh_queue

HERE = Path(__file__).parent
REQUEST_PROBLEM = re.compile(r"^(\d{3} for |giving up on )")
WEB_FILES_DIR = HERE.parent / "create web files"
TEST_DIR = HERE / "test-output"

REVIEW_ORDER = ["no_tmdb", "not_on_tmdb", "failed", "new", "added", "in_database"]

STATUS_LABELS = {
    "new": "New",
    "in_database": "In database",
    "added": "Already added, not built yet",
    "no_tmdb": "No TMDB ID, or Letterboxd refused the page",
    "not_on_tmdb": "Not found on TMDB",
    "failed": "TMDB error",
}

app = Flask(__name__)
paths = {
    "test": False,
    "output": OUTPUT_DIR,
    "additions": ADDITIONS_FILE,
    "films": FILMS_FILE,
    "pages": WEB_FILES_DIR / "markdown files",
}
state = {"running": False, "job": None, "log": [], "problems": [], "candidates": {}, "fetched": [], "errors": [],
         "message": None, "build_output": None}


class LogWriter(io.TextIOBase):
    def write(self, text):
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        state["log"].extend(lines)
        state["problems"].extend(line for line in lines if REQUEST_PROBLEM.match(line))
        return len(text)


def load_database():
    films = json.loads(FILMS_FILE.read_text(encoding="utf-8")) if FILMS_FILE.exists() else []
    return {f"{film['tmdb_type']}/{film['tmdb_id']}": film for film in films}


def known_films_cache(database, additions):
    known = list(database.items()) + [(key, entry) for key, entry in additions.items() if "letterboxd_url" in entry]
    cache = {}
    for key, film in known:
        kind, tmdb_id = key.split("/")
        cache[film_path(film["letterboxd_url"])] = {
            "title": film.get("letterboxd_title") or film["title"],
            "letterboxd_url": film["letterboxd_url"],
            "tmdb_type": kind,
            "tmdb_id": tmdb_id,
            "letterboxd_rating": film["letterboxd_rating"],
            "letterboxd_rating_count": film["letterboxd_rating_count"],
        }
    return cache


def show_details(candidate, details):
    candidate.update({
        "title": details.get("title") or candidate["title"],
        "year": details.get("year"),
        "directors": details.get("directors") or [],
        "description": details.get("description"),
        "poster_path": details.get("poster_path"),
    })


def make_candidate(record, source, genres, database, additions):
    candidate = {
        "source": source,
        "letterboxd": record,
        "title": record.get("title") or record["letterboxd_url"],
        "letterboxd_url": record["letterboxd_url"],
        "current": [],
        "ticked": [],
    }
    if not record.get("tmdb_id"):
        return record["letterboxd_url"], {**candidate, "key": None, "status": "no_tmdb"}

    key = f"{record['tmdb_type']}/{record['tmdb_id']}"
    candidate["key"] = key
    if key in database:
        candidate["status"] = "in_database"
        candidate["current"] = list(database[key]["themes"])
        show_details(candidate, database[key])
    elif key in additions:
        candidate["status"] = "added"
        show_details(candidate, additions[key].get("tmdb") or {})
    else:
        candidate["status"] = "new"
    if key in additions:
        candidate["current"] += [t for t in additions[key]["themes"] if t not in candidate["current"]]
    candidate["ticked"] = [g for g in genres if g not in candidate["current"]]
    return key, candidate


def records_for(url, cache):
    if "/list/" in url:
        return fetch_list(url if url.endswith("/") else url + "/", cache)
    if "/film/" in url:
        path = film_path(url)
        if path not in cache:
            cache[path] = fetch_film(path)
        return [cache[path] or {"title": url, "letterboxd_url": url}]
    state["errors"].append(f"Not a Letterboxd film or list address: {url}")
    return []


def fetch_tmdb_details(candidate):
    print(f"TMDB: {candidate['title']}")
    try:
        details = fetch_title(candidate["key"])
    except TmdbProblem as problem:
        candidate.update(status="failed", error=str(problem))
        return
    if details is None:
        candidate["status"] = "not_on_tmdb"
        return
    candidate["tmdb"] = details
    show_details(candidate, details)


def fetch_all(urls, genres):
    try:
        database = load_database()
        additions = load_additions(paths["additions"])
        cache = known_films_cache(database, additions)
        candidates = {}
        with contextlib.redirect_stdout(LogWriter()):
            try:
                letterboxd_live_check()
                tmdb_live_check()
            except (LetterboxdChanged, TmdbProblem) as problem:
                state["errors"].append(f"Nothing was fetched. {problem}")
                return
            for url in urls:
                print(f"Letterboxd: {url}")
                try:
                    records = records_for(url, cache)
                except LetterboxdChanged as problem:
                    state["errors"].append(str(problem))
                    state["fetched"].append({"url": url, "films": None})
                    continue
                state["fetched"].append({"url": url, "films": len(records)})
                for record in records:
                    key, candidate = make_candidate(record, url, genres, database, additions)
                    candidates.setdefault(key, candidate)
            for candidate in candidates.values():
                if candidate["status"] == "new":
                    fetch_tmdb_details(candidate)
        state["candidates"] = candidates
    except Exception as problem:
        state["errors"].append(f"Fetching stopped: {problem!r}")
    finally:
        state["running"] = False


def save_candidates(form):
    additions = load_additions(paths["additions"])
    today = date.today().isoformat()
    kept = form.getlist("keep")
    new_films = films_with_new_genres = 0
    for key, candidate in state["candidates"].items():
        ticked = [t for t in form.getlist(f"genre:{key}") if t in THEME_GENRES and t not in candidate["current"]]
        if candidate["status"] == "new" and key in kept:
            record = candidate["letterboxd"]
            additions[key] = {
                "letterboxd_url": record["letterboxd_url"],
                "letterboxd_title": record["title"],
                "letterboxd_rating": record.get("letterboxd_rating"),
                "letterboxd_rating_count": record.get("letterboxd_rating_count"),
                "themes": ticked,
                "added": today,
                "source": candidate["source"],
                "tmdb": candidate["tmdb"],
            }
            new_films += 1
        elif candidate["status"] in ("in_database", "added") and ticked:
            entry = additions.setdefault(key, {"themes": [], "added": today, "source": candidate["source"]})
            entry["themes"] += [t for t in ticked if t not in entry["themes"]]
            films_with_new_genres += 1
    paths["additions"].parent.mkdir(parents=True, exist_ok=True)
    ordered = dict(sorted(additions.items()))
    paths["additions"].write_text(json.dumps(ordered, indent=2, ensure_ascii=False), encoding="utf-8")
    return (f"Saved to {paths['additions']}: {new_films} new films, "
            f"{films_with_new_genres} films with new genres.")


@app.get("/")
def index():
    if state["running"]:
        return render_template("fetching.html", paths=paths, job=state["job"], tab=state["job"], log=state["log"][-25:])
    if state["candidates"]:
        candidates = sorted(state["candidates"].values(), key=lambda c: REVIEW_ORDER.index(c["status"]))
        return render_template("review.html", paths=paths, tab="add", candidates=candidates, genres=THEME_GENRES,
                               labels=STATUS_LABELS, errors=state["errors"], fetched=state["fetched"],
                               problems=state["problems"])
    additions = load_additions(paths["additions"])
    return render_template("add.html", paths=paths, genres=THEME_GENRES, additions_count=len(additions),
                           tab="add", **job_results("add"))


@app.post("/fetch")
def fetch():
    urls = [line.strip() for line in request.form["urls"].splitlines() if line.strip()]
    genres = [g for g in request.form.getlist("genre") if g in THEME_GENRES]
    if urls and not state["running"]:
        state.update(running=True, job="add", log=[], problems=[], candidates={}, fetched=[], errors=[],
                     message=None, build_output=None)
        threading.Thread(target=fetch_all, args=(urls, genres), daemon=True).start()
    return redirect(url_for("index"))


def run_build():
    commands = [
        [sys.executable, str(HERE / "build_database.py"), "--input", str(paths["output"]),
         "--additions", str(paths["additions"]), "--output", str(paths["films"])],
        [sys.executable, str(WEB_FILES_DIR / "create_markdown.py"),
         str(paths["films"]), "--output", str(paths["pages"])],
    ]
    output = []
    for command in commands:
        result = subprocess.run(command, cwd=HERE, capture_output=True, text=True)
        output.append(result.stdout + result.stderr)
        if result.returncode != 0:
            output.append(f"Stopped: {Path(command[1]).name} failed.")
            break
    return "\n".join(output)


@app.post("/save")
def save():
    if state["candidates"]:
        state["message"] = save_candidates(request.form)
        state.update(candidates={}, errors=[], problems=[], build_output=run_build())
    return redirect(url_for("index"))


@app.post("/discard")
def discard():
    state.update(candidates={}, errors=[], problems=[], message="Nothing saved.")
    return redirect(url_for("index"))


def job_results(job):
    if state["job"] != job:
        return {}
    return {"errors": state["errors"], "problems": state["problems"], "message": state["message"],
            "build_output": state["build_output"]}


def refresh_all(limit):
    try:
        with contextlib.redirect_stdout(LogWriter()):
            try:
                letterboxd_live_check()
                tmdb_live_check()
            except (LetterboxdChanged, TmdbProblem) as problem:
                state["errors"].append(f"Nothing was refreshed. {problem}")
                return
            try:
                state["message"] = refresh(paths["output"], paths["additions"], limit)
            except RefreshStopped as problem:
                state["errors"].append(str(problem))
                return
            print("Building…")
        state["build_output"] = run_build()
    except Exception as problem:
        state["errors"].append(f"Refresh stopped: {problem!r}")
    finally:
        state["running"] = False


@app.get("/refresh")
def refresh_page():
    if state["running"]:
        return render_template("fetching.html", paths=paths, job=state["job"], tab=state["job"], log=state["log"][-25:])
    queue = refresh_queue(load_stored(paths["output"], paths["additions"]))
    never = sum(1 for _, copies in queue if not last_refreshed(copies))
    return render_template("refresh.html", paths=paths, film_count=len(queue), never_refreshed=never,
                           tab="refresh", **job_results("refresh"))


@app.post("/refresh")
def start_refresh():
    limit = request.form.get("limit", type=int)
    if not state["running"]:
        state.update(running=True, job="refresh", log=[], problems=[], candidates={}, fetched=[], errors=[],
                     message=None, build_output=None)
        threading.Thread(target=refresh_all, args=(limit,), daemon=True).start()
    return redirect(url_for("refresh_page"))


def copy_test_files():
    paths["output"].mkdir(parents=True, exist_ok=True)
    for stored_file in OUTPUT_DIR.glob("*.json"):
        shutil.copy2(stored_file, paths["output"])
    paths["additions"].unlink(missing_ok=True)
    if ADDITIONS_FILE.exists():
        shutil.copy2(ADDITIONS_FILE, paths["additions"])


def remove_test_files():
    shutil.rmtree(paths["output"], ignore_errors=True)
    paths["additions"].unlink(missing_ok=True)
    paths["films"].unlink(missing_ok=True)
    shutil.rmtree(paths["pages"], ignore_errors=True)
    print(f"Removed {paths['output']}, {paths['additions']}, {paths['films']} and {paths['pages']}.")


def main():
    parser = argparse.ArgumentParser(description="Local web app for adding films to additions.json.")
    parser.add_argument("--test", action="store_true", help="save and build in test-output/ instead of the real files")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.test:
        paths.update(test=True, output=TEST_DIR / "output", additions=TEST_DIR / "additions.json",
                     films=TEST_DIR / "films.json", pages=TEST_DIR / "markdown files")
        copy_test_files()
    try:
        app.run(host="127.0.0.1", port=args.port)
    finally:
        if args.test:
            remove_test_files()


if __name__ == "__main__":
    main()
