# Ideas for the 2026 update

Started 2 December 2026. A working document: ideas, findings and to-dos for this year's update of the Xmas Movie Discovery site.

## Where things stand (4 December 2026)

- **Data project** (this repo): letterboxd scraper, refinement scripts, markdown generator. `refinement scripts/outputs/combined_posterpath.json` is the final output: 2,151 films, the 2,145 from the December 2025 run plus six films added back by hand from the first run's data (see Known gaps).
- **Website**: `../../scoutaloud/content/projects/xmas-movie-discovery/films/`, 2,140 film pages, one `xmas_genres` taxonomy, genre filter on the homepage. Built by Zola on Netlify from the `cybergrrl/scoutaloud` GitHub repo.
- **History**: there were two scraping runs in December 2025. The first (10 December) was pushed to GitHub; the second (14 and 15 December), which built the live site, stayed uncommitted in `~/Documents/codebar/xmas movie discovery/` until 4 December 2026, when it was brought into this repo. Per-list scraper output of both runs is now kept here: `letterboxd scraper/scraper_outputs/` (second run) and `letterboxd scraper/scraper_outputs_first_run/` (first run, used lists only). Rejected lists are commented-out lines with notes in `letterboxd scraper/input/*.txt`.
- **Known gaps**:
  - Rejecting the British list (blamyfranks "A Very British Christmas") also lost good films. Added back on 4 December 2026: *Boxing Day* (2021), *Jack in Time for Christmas* (2024), *Roald & Beatrix: The Tail of the Curious Mouse* (2020), *Surviving Christmas with the Relatives* (2018). Staying out: *Miss Potter*, *Bridget Jones's Diary*, *Saltburn*, *Wallace & Gromit: Vengeance Most Fowl*.
  - syoir moved their short films to a separate list, so *The Postie* (2019) and *Will You Merry Me?* (2020) dropped out of the second run. Added back on 4 December 2026, and syoir's shorts list is now in `queer.txt`.
  - Five films lost to a file name clash in `create_markdown.py` (files named `title_year.md`): four *A Christmas Carol* versions (1994, 2018, two from 2019) and a second *Krampus* (2015). New file names must be unique: use the Letterboxd slug or TMDB ID.
  - The six films added back are in the final output but do not have site pages yet.

## Letterboxd: move to TMDB

Letterboxd now refuses the scraper's per-film statistics requests (403, December 2026), and its API is by request only and not granted for personal projects. Their own advice for film data is to use TMDB.

- [ ] Keep only the bare minimum from Letterboxd: the film's Letterboxd URL (for the "View on Letterboxd" link), entered by hand or taken from my own list exports.
- [ ] Write a TMDB script that fetches everything the site shows: title, year, description, director, cast, runtime, countries, genres, poster, rating.
- [ ] Decide on the rating: TMDB's rating replaces the Letterboxd average (a different audience; Letterboxd ratings and reviews are no longer an option).
- [ ] Curate new films through my own Letterboxd lists and use Letterboxd's account export (allowed), instead of scraping other people's lists.

## 0. One source of truth (do this first)

Every idea below is easier with one master data file that everything is built from.

- [ ] Build `films.json` from `combined_posterpath.json` (now matching the site, plus the two additions), keyed by TMDB ID.
- [ ] From then on: change `films.json`, then regenerate the pages. Never edit film pages by hand; keep hand edits (extra genres, exclusions) in `films.json`.
- [ ] Add the TMDB ID to each page's front matter: it unlocks ratings, streaming data and links to TMDB.

## 1. New films of 2026

Few new Christmas films each year (tens, not hundreds), so a light process is enough.

Sources of candidates:
- **TMDB discover**: films released in 2026 with the keyword "christmas" (and related keywords such as "santa claus", "christmas party"). Free, official API, no scraping.
- **My own Letterboxd lists**, through the account export.
- **Manual**: paste a single TMDB film URL.

Candidates already in `films.json` are skipped; the rest wait for my yes or no (see section 2). A rejected film is remembered so it is not suggested again.

## 2. A small tool to add films

**Decision leaning: local only.** A page on the public site would need a login, a backend and secrets on Netlify, and it is only for me a few times a year. A local tool needs none of that and nobody else can reach it.

Sketch: `python admin.py` starts a page at `http://localhost:8000`:
1. Paste a TMDB URL, load a Letterboxd export, or press "Find new 2026 films" (TMDB discover).
2. The tool shows a grid of candidates with poster, year, description, and an "already in database" or "previously rejected" marker.
3. I tick keep or reject per film and add genres (Hallmark, Queer, Royal Christmas and so on) with checkboxes.
4. "Save" adds the kept films to `films.json` and writes their pages straight into the Zola content folder.
5. I review with `zola serve`, then commit and push the site as usual.

## 3. New website features

### 3a. Things Zola can do on its own (no JavaScript)

- **Top rated**: a page that sorts all films by rating, built in a template with `sort(attribute="extra.average_rating")`. Possible variations: hidden gems, newest.
- **Actor and director pages**: extra taxonomies (e.g. `xmas_cast`, `xmas_directors`), so every film page links to "all Christmas films with this actor". Limit cast to the top 5 to 8 billed names, otherwise there are tens of thousands of actor pages.
- **Decades**: a `xmas_decades` taxonomy (1940s, 1980s…) for browsing by era.
- **Country or language**: a taxonomy for international Christmas films.

### 3b. Search (needs a little JavaScript)

Zola's built-in search index covers only title, description and page text, and covers the whole site (blog posts included), so it cannot search by cast or year well. Better: the build writes a compact `films.json` (title, year, director, top cast, genres, rating, slug) into `static/`, and one search page filters it in the browser as you type. About 2,000 films should come to a few hundred KB, much less compressed. This breaks the site's "avoid JavaScript" rule, but search is a fair exception; the rest of the site stays plain HTML.

### 3c. Where to watch

TMDB's `/movie/{id}/watch/providers` endpoint (data from JustWatch) gives, per country, which services stream, rent or sell each film, plus a link to the film's TMDB watch page. Notes from the docs:
- **JustWatch must be credited** wherever the data is shown, or TMDB revokes API access.
- No deep links into Netflix and so on: only the TMDB watch page link.
- It covers **streaming catalogues** (Netflix, BBC iPlayer, Channel 4, Disney+, Prime Video…), not broadcast schedules, so "on BBC iPlayer now" works, "on BBC One tonight" does not.

How it could work: a script fetches providers for one country (UK) for every film, writes them into the film pages' front matter, and a `xmas_streaming` taxonomy turns that into pages such as "Christmas films on Netflix UK" and "on BBC iPlayer". Plain Zola, no JavaScript. Each page shows "checked on <date>".

### 3d. How fresh does data need to be?

- **Ratings** barely move for old films: update once a season.
- **Streaming** changes weekly, and matters most in November and December: refresh once a week (or daily) during the season, not at all the rest of the year.
- **Automation**: a scheduled GitHub Action in the scoutaloud repo runs the fetch script (TMDB key as a GitHub secret), commits only if something changed, and Netlify rebuilds. No server, nothing to run on my machine. TMDB's API is free for non-commercial use.

## Suggested order

1. Source of truth (section 0) and the TMDB script (Letterboxd section).
2. Local add tool and the 2026 films (sections 1 and 2): useful straight away for this season.
3. Zola-only features: top rated, actors, decades (3a).
4. Where to watch for the UK, with a weekly GitHub Action (3c, 3d).
5. Search page (3b).

## Open questions

- Which country or countries for streaming: UK only, or also Germany/US?
- Should rejected films be visible to me somewhere (a `rejected.json`), so I can change my mind?
- Is the site's genre taxonomy staying as is, or are new genres coming this year?
- Queer tag: kept loose for now (side characters count), though syoir and some of my 2025 notes use a stricter standard (main LGBT character or couple).
