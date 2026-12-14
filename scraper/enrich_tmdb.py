#!/usr/bin/env python3
"""
Fill in the LANGUAGE of films in films.json using the film's original language
on TMDB (The Movie Database).

How a film is looked up
  1. By its IMDb ID (exact), if films.json has one.
  2. Otherwise by title + year on TMDB. A title match is only accepted when it is
     unambiguous, so a wrong film is never used.

Only the language is filled in. Director / music director are never touched, and a
language you typed by hand is never changed. Anything that cannot be resolved stays
blank, and the log says why.

Needs a free TMDB key in the TMDB_API_KEY secret.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

import requests

FILMS_FILE = "films.json"
NOTE_FILE = "new_films.txt"
API = "https://api.themoviedb.org/3"
MAX_PER_RUN = 60

LANGUAGES = {
    "ml": "Malayalam", "te": "Telugu", "hi": "Hindi", "ta": "Tamil",
    "kn": "Kannada", "or": "Odia", "bn": "Bengali", "mr": "Marathi",
    "pa": "Punjabi", "gu": "Gujarati", "en": "English", "ur": "Urdu",
    "as": "Assamese", "ne": "Nepali", "ko": "Korean", "ja": "Japanese",
}
INDIAN = {"ml", "te", "ta", "hi", "kn", "or", "bn", "mr", "pa", "gu", "as", "ur"}


def norm(text):
    return re.sub(r"[^a-z0-9]+", "", str(text).lower())


def make_session(key):
    session = requests.Session()
    if key.startswith("eyJ"):                       # v4 "read access token"
        session.headers["Authorization"] = f"Bearer {key}"
        session.params = {}
    else:                                           # normal v3 API key
        session.params = {"api_key": key}
    return session


def tmdb_get(session, path, **params):
    resp = session.get(f"{API}{path}", params=params, timeout=30)
    if resp.status_code == 401:
        sys.exit("TMDB rejected the key (401). Check the TMDB_API_KEY secret.")
    resp.raise_for_status()
    return resp.json()


def by_imdb_id(session, imdb_id):
    movies = tmdb_get(session, f"/find/{imdb_id}", external_source="imdb_id").get("movie_results") or []
    return movies[0].get("original_language") if movies else None


def by_title(session, title, year):
    """Original-language code for a film found by title + year, or None if unsure."""
    wanted = norm(title)
    for yr in (year, year - 1, year + 1):
        results = tmdb_get(session, "/search/movie", query=title, year=yr).get("results") or []
        same = [r for r in results
                if wanted in (norm(r.get("title", "")), norm(r.get("original_title", "")))]
        if not same:
            continue
        indian = [r for r in same if r.get("original_language") in INDIAN]
        pool = indian or same
        codes = {r.get("original_language") for r in pool}
        if len(codes) == 1:
            return codes.pop()
    return None


def resolve(session, film):
    """(language name or None, short note on how it was found / why not)."""
    code, how = None, ""
    if film.get("imdb_id"):
        code, how = by_imdb_id(session, film["imdb_id"]), "IMDb ID"
        if not code:
            how = "IMDb ID not on TMDB"
    if not code:
        code = by_title(session, film["title"], int(film["year"]))
        how = "title + year" if code else (how + "; " if how else "") + "no clear match by title + year"
    name = LANGUAGES.get(code or "")
    if code and not name:
        return None, f"language code '{code}' is not in my list"
    return name, how


def enrich(films, resolver):
    """Fill blank languages in place. resolver(film) -> (name or None, note)."""
    report, calls = [], 0
    for film in films:
        if film.get("lang"):
            continue
        if calls >= MAX_PER_RUN:
            break
        calls += 1
        name, note = resolver(film)
        if name:
            film["lang"] = name
        report.append((film, name, note))
    return report


def write_report(report):
    done = [(f, n, why) for f, n, why in report if n]
    if not done:
        return
    lines = []
    if os.path.exists(NOTE_FILE):
        with open(NOTE_FILE, encoding="utf-8") as fh:
            lines = fh.read().rstrip("\n").split("\n") + [""]
    lines += ["Language filled in automatically (original language on TMDB):", ""]
    lines += [f"- {f['title']} ({f['year']}) - {n}" for f, n, _ in done]
    with open(NOTE_FILE, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main():
    key = os.environ.get("TMDB_API_KEY", "").strip()
    if not key:
        print("::warning::TMDB_API_KEY is not set, so no languages were filled in. "
              "Add it under Settings > Secrets and variables > Actions.")
        return
    with open(FILMS_FILE, encoding="utf-8") as fh:
        data = json.load(fh)
    session = make_session(key)
    report = enrich(data["films"], lambda film: resolve(session, film))

    blank_before = len(report)
    filled = [(f, n, why) for f, n, why in report if n]
    print(f"{blank_before} film(s) had no language; filled {len(filled)}.")
    for f, n, why in filled:
        print(f"  + {f['title']} ({f['year']}): {n}   [{why}]")
    for f, n, why in report:
        if not n:
            print(f"  - {f['title']} ({f['year']}): left blank - {why}")
    if not filled:
        return

    data["last_updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(FILMS_FILE, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    write_report(report)


if __name__ == "__main__":
    main()
