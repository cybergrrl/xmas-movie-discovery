"""Fetch films from Letterboxd lists: rating, number of ratings and TMDB ID for every film."""
import argparse
import json
import re
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://letterboxd.com"
HERE = Path(__file__).parent
DELAY_SECONDS = 0.3
MAX_EMPTY_IN_A_ROW = 10
LIST_PAGE_SIZE = 100

CHECK_LIST = "https://letterboxd.com/wahrhaftig/list/top-100-christmas-movies-of-all-time/"
CHECK_FILMS = {
    "/film/scrooge-1970/": ("movie", "13765"),
    "/film/hogfather-2006/": ("tv", "4475"),
}
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/115.0"}

session = requests.Session()
session.headers.update(HEADERS)


class LetterboxdChanged(Exception):
    pass


def get_page(url):
    for attempt in range(3):
        time.sleep(DELAY_SECONDS)
        response = session.get(url, timeout=30)
        if response.status_code == 200:
            return response.text
        if response.status_code in (429, 500, 502, 503, 504):
            wait = 30 * (attempt + 1)
            print(f"  {response.status_code} for {url}, waiting {wait}s")
            time.sleep(wait)
            continue
        print(f"  {response.status_code} for {url}, skipping")
        return None
    print(f"  giving up on {url}")
    return None


def read_list_urls(input_file):
    urls = []
    for line in input_file.read_text(encoding="utf-8").splitlines():
        url = line.split("#", 1)[0].strip()
        if url:
            urls.append(url if url.endswith("/") else url + "/")
    return urls


def stated_film_count(soup):
    description = soup.find("meta", attrs={"name": "description"})
    found = re.search(r"A list of ([\d,]+) films?", description.get("content", "")) if description else None
    return int(found.group(1).replace(",", "")) if found else None


def parse_list_page(html):
    soup = BeautifulSoup(html, "html.parser")
    grid = soup.select_one("ul.poster-list")
    if grid is None:
        raise LetterboxdChanged("list page has no film grid (ul.poster-list).")
    stated = stated_film_count(soup)
    if stated is None:
        raise LetterboxdChanged("list page does not say how many films the list has.")
    films = [
        {"title": poster.get("data-item-name"), "path": poster["data-item-link"]}
        for poster in grid.select("[data-item-link]")
    ]
    next_link = soup.select_one(".paginate-nextprev a.next")
    next_url = BASE_URL + next_link["href"] if next_link else None
    return films, next_url, stated


def films_on_list(list_url, limit=None):
    films = []
    stated = None
    page_url = list_url
    while page_url:
        html = get_page(page_url)
        if html is None:
            break
        try:
            page_films, page_url, stated = parse_list_page(html)
        except LetterboxdChanged as problem:
            raise LetterboxdChanged(f"{page_url}: {problem}")
        films.extend(page_films)
        if limit and len(films) >= limit:
            return films[:limit]
    if stated is not None and len(films) != stated:
        raise LetterboxdChanged(f"{list_url}: the list says {stated} films, but {len(films)} were found.")
    return films


def film_path(url_or_path):
    path = re.sub(r"^(https?://)?(www\.)?letterboxd\.com", "", url_or_path.strip())
    return path if path.endswith("/") else path + "/"


def parse_film_page(html):
    soup = BeautifulSoup(html, "html.parser")
    tmdb = re.search(r"themoviedb\.org/(movie|tv)/(\d+)", html)
    title = soup.find("meta", property="og:title")
    rating = rating_count = None
    structured = soup.find("script", type="application/ld+json")
    if structured:
        text = re.sub(r"/\*.*?\*/", "", structured.string or "", flags=re.S)
        aggregate = json.loads(text).get("aggregateRating", {})
        rating = aggregate.get("ratingValue")
        rating_count = aggregate.get("ratingCount")

    return {
        "title": title["content"] if title else None,
        "tmdb_id": tmdb.group(2) if tmdb else None,
        "tmdb_type": tmdb.group(1) if tmdb else None,
        "letterboxd_rating": rating,
        "letterboxd_rating_count": rating_count,
    }


def fetch_film(url_or_path):
    path = film_path(url_or_path)
    html = get_page(BASE_URL + path)
    if html is None:
        return None
    details = parse_film_page(html)
    return {
        "title": details.pop("title"),
        "letterboxd_url": BASE_URL + path,
        **details,
    }


def is_empty(film):
    return film is None or not film["tmdb_id"]


def fetch_list(list_url, cache=None, limit=None):
    cache = {} if cache is None else cache
    records = []
    empty_in_a_row = 0
    for listed in films_on_list(list_url, limit):
        path = listed["path"]
        if path not in cache:
            print(f"   {listed['title']}")
            cache[path] = fetch_film(path)
            empty_in_a_row = empty_in_a_row + 1 if is_empty(cache[path]) else 0
            if empty_in_a_row >= MAX_EMPTY_IN_A_ROW:
                raise LetterboxdChanged(
                    f"{empty_in_a_row} films in a row came back without a TMDB ID "
                    f"(last: {listed['title']}). Letterboxd may have changed or blocked its pages.")
        film = cache[path] or {"title": listed["title"], "letterboxd_url": BASE_URL + path}
        records.append({**film, "title": film.get("title") or listed["title"], "lists": [list_url]})
    return records


def live_check():
    print("Live check: is Letterboxd still giving us what we need?")
    problems = []

    html = get_page(CHECK_LIST)
    if html is None:
        problems.append(f"list page could not be fetched: {CHECK_LIST}")
    else:
        try:
            films, next_url, stated = parse_list_page(html)
            if len(films) != LIST_PAGE_SIZE:
                problems.append(f"list page: expected {LIST_PAGE_SIZE} films, found {len(films)} (list layout changed?)")
            if not next_url:
                problems.append("list page: no 'next page' link found (pagination changed?)")
            if stated <= LIST_PAGE_SIZE:
                problems.append(f"list page: says the list has {stated} films, expected more than {LIST_PAGE_SIZE}")
        except LetterboxdChanged as problem:
            problems.append(f"list page: {problem}")

    for path, (expected_type, expected_id) in CHECK_FILMS.items():
        details = fetch_film(path)
        if details is None:
            problems.append(f"{path}: page could not be fetched")
            continue
        if (details["tmdb_type"], details["tmdb_id"]) != (expected_type, expected_id):
            problems.append(f"{path}: expected TMDB {expected_type} {expected_id}, "
                            f"found {details['tmdb_type']} {details['tmdb_id']}")
        if details["letterboxd_rating"] is None:
            problems.append(f"{path}: no rating found (structured data changed?)")
        if not details["title"]:
            problems.append(f"{path}: no title found (page layout changed?)")

    if problems:
        raise LetterboxdChanged("Live check failed:\n  " + "\n  ".join(problems))
    print("Live check passed.\n")


def fetch_theme(input_file, output_dir, cache, limit=None):
    theme = input_file.stem
    films = {}
    for list_url in read_list_urls(input_file):
        print(f"[{theme}] list {list_url}")
        try:
            records = fetch_list(list_url, cache, limit)
        except LetterboxdChanged as problem:
            raise LetterboxdChanged(f"{problem} Nothing was written for '{theme}'.")
        print(f"[{theme}]   {len(records)} films")
        for record in records:
            url = record["letterboxd_url"]
            if url in films:
                films[url]["lists"].append(list_url)
            else:
                films[url] = record

    output_file = output_dir / f"{theme}.json"
    output_file.write_text(json.dumps(list(films.values()), indent=2, ensure_ascii=False), encoding="utf-8")
    missing = [f["title"] for f in films.values() if not f.get("tmdb_id")]
    print(f"[{theme}] {len(films)} films written to {output_file}")
    if missing:
        print(f"[{theme}] no TMDB ID for: {', '.join(missing)}")


NOT_THEMES = {"tmdb.json"}


def load_themes(output_dir=HERE / "output"):
    return {
        theme_file.stem: json.loads(theme_file.read_text(encoding="utf-8"))
        for theme_file in sorted(output_dir.glob("*.json"))
        if theme_file.name not in NOT_THEMES
    }


def main():
    parser = argparse.ArgumentParser(description="Fetch films from Letterboxd lists.")
    parser.add_argument("files", nargs="*", type=Path, help="input files (default: every .txt in input/)")
    parser.add_argument("--limit", type=int, help="only the first N films of each list, for testing")
    parser.add_argument("--output", type=Path, default=HERE / "output", help="output folder")
    parser.add_argument("--check-only", action="store_true", help="run the live check and stop")
    args = parser.parse_args()

    files = args.files or sorted((HERE / "input").glob("*.txt"))
    if not files:
        sys.exit("No input files found.")

    try:
        live_check()
        if args.check_only:
            return
        args.output.mkdir(exist_ok=True)
        cache = {}
        for input_file in files:
            fetch_theme(input_file, args.output, cache, args.limit)
    except LetterboxdChanged as problem:
        sys.exit(f"\nSTOPPED. {problem}")


if __name__ == "__main__":
    main()
