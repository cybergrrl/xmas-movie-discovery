"""Turn films.json into one Zola markdown page per film, named after the film's Letterboxd address."""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).parent
DEFAULT_INPUT = HERE.parent / "build database" / "films.json"
OUTPUT_DIR = HERE / "markdown files"


def toml_value(value):
    return json.dumps(value, ensure_ascii=False)


def page_name(film):
    return film["letterboxd_url"].rstrip("/").split("/")[-1] + ".md"


def decades(film):
    if not film["year"]:
        return []
    if film["year"] < 1930:
        return ["Before 1930"]
    return [f"{film['year'] // 10 * 10}s"]


def film_to_markdown(film):
    extra = {
        "film_url": film["letterboxd_url"],
        "tmdb_type": film["tmdb_type"],
        "tmdb_id": film["tmdb_id"],
        "tmdb_poster_path": film["poster_path"],
        "year": film["year"],
        "director": ", ".join(film["directors"]) or None,
        "runtime": film["runtime"],
        "countries": film["countries"] or None,
        "original_language": film["original_language"],
        "spoken_languages": film["spoken_languages"] or None,
        "average_rating": film["letterboxd_rating"],
        "cast": film["cast"] or None,
        "cast_count": film["cast_count"] or None,
    }
    extra_lines = [f"{key} = {toml_value(value)}" for key, value in extra.items() if value is not None]
    return "\n".join([
        "+++",
        f"title = {toml_value(film['title'])}",
        'template = "xmas-movie-page.html"',
        f"description = {toml_value(film['description'] or '')}",
        "",
        "[taxonomies]",
        f"xmas_genres = {toml_value(film['genres'])}",
        f"xmas_decades = {toml_value(decades(film))}",
        "",
        "[extra]",
        *extra_lines,
        "+++",
        "",
    ])


def main():
    parser = argparse.ArgumentParser(description="Turn films.json into one markdown page per film.")
    parser.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT, help="films.json (default: ../build database/films.json)")
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR, help="folder for the pages (default: markdown files/)")
    args = parser.parse_args()

    films = json.loads(args.input.read_text(encoding="utf-8"))
    args.output.mkdir(parents=True, exist_ok=True)
    for old_page in args.output.glob("*.md"):
        old_page.unlink()
    for film in films:
        (args.output / page_name(film)).write_text(film_to_markdown(film), encoding="utf-8")
    print(f"Wrote {len(films)} pages to {args.output}")


if __name__ == "__main__":
    main()
