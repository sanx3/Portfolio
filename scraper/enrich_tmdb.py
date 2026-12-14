#!/usr/bin/env python3
"""
Fill in the LANGUAGE of films in films.json, using the film's original
language on TMDB (The Movie Database), looked up by its IMDb ID.

Only the language is filled in. Director and music director are NOT touched -
you add those by hand in films.json.

Rules
  * Only a blank language ("") is filled. A language you typed is never changed.
  * If TMDB does not know the film, the language stays blank.
  * Films that get a language are listed in new_films.txt (which becomes a
    GitHub Issue) so you can double-check them.

Needs a free TMDB key in the TMDB_API_KEY secret. Without it the script does
nothing.
"""
import json
import os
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


def make_session(key):
    session = requests.Session()
    if key.startswith("eyJ"):                       # v4 "read access token"
        session.headers["Authorization"] = f"Bearer {key}"
        session.params = {}
    else:                                           # normal v3 API key
        session.params = {"api_key": key}
    return session


def lookup_language(session, imdb_id):
    """Original language name for an IMDb title ID, or None if unknown."""
    resp = session.get(f"{API}/find/{imdb_id}",
                       params={"external_source": "imdb_id"}, timeout=30)
    if resp.status_code == 401:
        sys.exit("TMDB rejected the key (401). Check the TMDB_API_KEY secret.")
    resp.raise_for_status()
    movies = resp.json().get("movie_results") or []
    if not movies:
        return None
    return LANGUAGES.get(movies[0].get("original_language") or "") or None


def enrich(films, fetch):
    """Fill blank languages in place. `fetch(imdb_id)` returns a name or None."""
    report, calls = [], 0
    for film in films:
        if film.get("lang") or not film.get("imdb_id"):
            continue
        if calls >= MAX_PER_RUN:
            break
        calls += 1
        language = fetch(film["imdb_id"])
        if language:
            film["lang"] = language
        report.append((film, language))
    return report


def write_report(report):
    done = [(f, lang) for f, lang in report if lang]
    if not done:
        return
    lines = []
    if os.path.exists(NOTE_FILE):
        with open(NOTE_FILE, encoding="utf-8") as fh:
            lines = fh.read().rstrip("\n").split("\n") + [""]
    lines.append("Language filled in automatically (original language on TMDB):")
    lines.append("")
    for film, lang in done:
        lines.append(f"- {film['title']} ({film['year']}) - {lang}")
    with open(NOTE_FILE, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main():
    key = os.environ.get("TMDB_API_KEY", "").strip()
    if not key:
        print("TMDB_API_KEY is not set - skipping the language lookup.")
        return
    with open(FILMS_FILE, encoding="utf-8") as fh:
        data = json.load(fh)
    session = make_session(key)
    report = enrich(data["films"], lambda imdb_id: lookup_language(session, imdb_id))

    filled = [(f["title"], lang) for f, lang in report if lang]
    unknown = [f["title"] for f, lang in report if not lang]
    print(f"Checked {len(report)} film(s) without a language; filled {len(filled)}.")
    for title, lang in filled:
        print(f"  + {title}: {lang}")
    if unknown:
        print("Language not available (left blank): " + ", ".join(unknown))
    if not filled:
        return

    data["last_updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(FILMS_FILE, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    write_report(report)


if __name__ == "__main__":
    main()
