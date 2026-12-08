"""Refresh the Letterboxd ratings and TMDB details of the films in the theme files, tmdb.json and additions.json."""
import json
from datetime import date

from build_database import load_additions
from fetch_letterboxd_lists import MAX_EMPTY_IN_A_ROW, fetch_film, load_themes
from fetch_tmdb import MAX_ERRORS_IN_A_ROW, TmdbProblem, fetch_title, load_tmdb

SAVE_EVERY = 50


class RefreshStopped(Exception):
    pass


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def load_stored(output_dir, additions_file):
    return {
        "themes": load_themes(output_dir),
        "tmdb": load_tmdb(output_dir / "tmdb.json"),
        "additions": load_additions(additions_file),
    }


def save_stored(stored, output_dir, additions_file):
    for theme, records in stored["themes"].items():
        write_json(output_dir / f"{theme}.json", records)
    write_json(output_dir / "tmdb.json", dict(sorted(stored["tmdb"].items())))
    if stored["additions"] or additions_file.exists():
        write_json(additions_file, dict(sorted(stored["additions"].items())))


def copies_by_film(stored):
    films = {}
    for records in stored["themes"].values():
        for record in records:
            if record.get("tmdb_id"):
                films.setdefault(f"{record['tmdb_type']}/{record['tmdb_id']}", []).append(record)
    for key, entry in stored["additions"].items():
        if "tmdb" in entry:
            films.setdefault(key, []).append(entry)
    return films


def last_refreshed(copies):
    return min(copy.get("refreshed", "") for copy in copies)


def refresh_queue(stored):
    films = copies_by_film(stored)
    return sorted(films.items(), key=lambda item: (last_refreshed(item[1]), item[0]))


def film_name(copies):
    return copies[0].get("title") or copies[0].get("letterboxd_title") or copies[0]["letterboxd_url"]


def refresh_letterboxd(key, copies):
    fetched = fetch_film(copies[0]["letterboxd_url"])
    if fetched is None:
        return "Letterboxd page not fetched, old rating kept", key
    for copy in copies:
        copy["letterboxd_rating"] = fetched["letterboxd_rating"]
        copy["letterboxd_rating_count"] = fetched["letterboxd_rating_count"]
    if not fetched["tmdb_id"]:
        return "Letterboxd page no longer links to TMDB", key
    return None, f"{fetched['tmdb_type']}/{fetched['tmdb_id']}"


def add_missing_fields(existing, entry):
    for field, value in entry.items():
        existing.setdefault(field, value)
    existing["themes"] += [theme for theme in entry["themes"] if theme not in existing["themes"]]


def move_film(stored, old_key, new_key, copies):
    tmdb_type, tmdb_id = new_key.split("/")
    for copy in copies:
        if "tmdb_id" in copy:
            copy["tmdb_type"], copy["tmdb_id"] = tmdb_type, tmdb_id
    stored["tmdb"].pop(old_key, None)
    entry = stored["additions"].pop(old_key, None)
    if entry is None:
        return
    if new_key in stored["additions"]:
        add_missing_fields(stored["additions"][new_key], entry)
    else:
        stored["additions"][new_key] = entry


def refresh_tmdb(key, linked_key, copies, stored):
    details = fetch_title(linked_key)
    if details is None:
        if linked_key != key:
            return f"Letterboxd page now links to {linked_key}, which TMDB does not have; old details kept", False
        return "not found on TMDB, old details kept", False
    added_copies = [copy for copy in copies if "tmdb" in copy]
    for copy in added_copies:
        copy["tmdb"] = details
    if not added_copies:
        stored["tmdb"][linked_key] = details
    if linked_key != key:
        move_film(stored, key, linked_key, copies)
        return None, True
    return None, False


def refresh(output_dir, additions_file, limit=None):
    stored = load_stored(output_dir, additions_file)
    queue = refresh_queue(stored)[:limit] if limit else refresh_queue(stored)
    today = date.today().isoformat()
    problems = []
    moves = []
    letterboxd_failures = tmdb_failures = refreshed = 0
    try:
        for number, (key, copies) in enumerate(queue, 1):
            name = film_name(copies)
            print(f"[{number}/{len(queue)}] {name}")
            film_problems = []

            letterboxd_problem, linked_key = refresh_letterboxd(key, copies)
            letterboxd_failures = letterboxd_failures + 1 if letterboxd_problem else 0
            if letterboxd_problem:
                film_problems.append(letterboxd_problem)

            try:
                tmdb_problem, moved = refresh_tmdb(key, linked_key, copies, stored)
                tmdb_failures = 0
            except TmdbProblem as problem:
                tmdb_problem, moved = f"{problem}, old details kept", False
                tmdb_failures += 1
            if tmdb_problem:
                film_problems.append(f"TMDB: {tmdb_problem}")
            if moved:
                moves.append(f"{name}: {key} → {linked_key}")

            if film_problems:
                problems.append(f"{name} ({key}): {'; '.join(film_problems)}")
            else:
                for copy in copies:
                    copy["refreshed"] = today
                refreshed += 1

            if letterboxd_failures >= MAX_EMPTY_IN_A_ROW or tmdb_failures >= MAX_ERRORS_IN_A_ROW:
                raise RefreshStopped(
                    f"Refresh stopped after {number} films: {letterboxd_failures} Letterboxd and "
                    f"{tmdb_failures} TMDB failures in a row. The films refreshed so far are saved; "
                    f"nothing was built.\n" + "\n".join(problems))
            if number % SAVE_EVERY == 0:
                save_stored(stored, output_dir, additions_file)
    finally:
        save_stored(stored, output_dir, additions_file)

    report = f"Refreshed {refreshed} of {len(queue)} films."
    if moves:
        report += f"\n\nMoved to the TMDB entry their Letterboxd page now links to ({len(moves)}):\n" + "\n".join(moves)
    if problems:
        report += f"\n\nKept the old values for {len(problems)} films:\n" + "\n".join(problems)
    return report
