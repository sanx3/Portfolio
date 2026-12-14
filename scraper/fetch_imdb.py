#!/usr/bin/env python3
"""
Sync the filmography on IMDb (nm15360041) into films.json.

How it works
  1. Asks an Apify "IMDb People Scraper" actor for the filmography of NAME_ID.
     (IMDb blocks plain scripts, so a scraping service does the fetching.)
  2. Matches every IMDb credit against films.json.
  3. Films already in films.json keep their hand-entered details
     (language, director, music director).
  4. Films that are not in films.json yet are ADDED with blank details and
     listed in new_films.txt, so you know what to fill in.

Safety: nothing is ever deleted, and if the response looks wrong the script
stops without touching films.json.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

import requests

NAME_ID = "nm15360041"
ACTOR = "crawlyth-forge~imdb-people-scraper"
RUN_URL = f"https://api.apify.com/v2/acts/{ACTOR}/run-sync-get-dataset-items"
FILMS_FILE = "films.json"
NEW_FILMS_FILE = "new_films.txt"

# Credits of these IMDb title types are not feature films, so they are left out.
SKIP_TYPES = {
    "tvepisode", "tvseries", "tvminiseries", "tvspecial", "tvshort",
    "short", "videogame", "musicvideo", "podcastseries", "podcastepisode",
}


def norm(text):
    return re.sub(r"[^a-z0-9]+", "", str(text).lower())


def pick(row, *keys):
    for key in keys:
        value = row.get(key)
        if value not in (None, "", []):
            return value
    return None


TITLE_ID = re.compile(r"tt\d{6,}")


def find_title_id(row):
    """IMDb title ID (tt1234567) of a filmography row, whatever field it is stored in."""
    for key in ("titleId", "tconst", "title_id", "imdbTitleId", "titleImdbId"):
        value = row.get(key)
        if isinstance(value, str) and TITLE_ID.fullmatch(value):
            return value
    for value in row.values():                      # e.g. a url like .../title/tt1234567/
        if isinstance(value, str):
            match = TITLE_ID.search(value)
            if match:
                return match.group(0)
    return None


def fetch_rows(token):
    payload = {
        "mode": "byIds",
        "nameIds": [NAME_ID],
        "sections": ["filmography"],
        "maxItems": 500,
        "maxItemsPerPerson": 500,
    }
    resp = requests.post(
        RUN_URL,
        headers={"Authorization": f"Bearer {token}"},
        json=payload,
        timeout=330,
    )
    if resp.status_code >= 400:
        sys.exit(f"Apify returned HTTP {resp.status_code}: {resp.text[:300]}")
    data = resp.json()
    if not isinstance(data, list):
        sys.exit(f"Unexpected response from Apify: {str(data)[:300]}")
    return data


def parse_credits(rows):
    """Turn Apify filmography rows into a de-duplicated list of feature credits."""
    credits = {}
    skipped_type = skipped_year = 0
    for row in rows:
        if str(row.get("recordType", "")).lower() != "filmography":
            continue
        title = pick(row, "title", "titleText")
        if not title:
            continue
        if norm(pick(row, "titleType", "type") or "") in SKIP_TYPES:
            skipped_type += 1
            continue
        try:
            year = int(str(pick(row, "year", "releaseYear"))[:4])
        except (TypeError, ValueError):
            skipped_year += 1
            continue
        title_id = find_title_id(row)
        key = title_id or f"{norm(title)}-{year}"
        credits[key] = {"imdb_id": title_id, "title": str(title).strip(), "year": year}
    return list(credits.values()), skipped_type, skipped_year


def find_match(credit, films):
    """Find the entry in films.json that is the same film as this IMDb credit."""
    if credit["imdb_id"]:
        for film in films:
            if film.get("imdb_id") == credit["imdb_id"]:
                return film
    wanted = norm(credit["title"])
    for film in films:
        if norm(film["title"]) == wanted:
            return film
    # IMDb sometimes has a longer title ("Paleri Manikyam: Oru ...").
    for film in films:
        have = norm(film["title"])
        if (
            int(film["year"]) == credit["year"]
            and min(len(have), len(wanted)) >= 6
            and (have.startswith(wanted) or wanted.startswith(have))
        ):
            return film
    return None


def merge(existing, credits):
    films = [dict(f) for f in existing]
    new = []
    for credit in credits:
        film = find_match(credit, films)
        if film:
            if credit["imdb_id"] and not film.get("imdb_id"):
                film["imdb_id"] = credit["imdb_id"]
            continue
        entry = {"year": credit["year"], "title": credit["title"],
                 "lang": "", "dir": "—", "music": "—"}
        if credit["imdb_id"]:
            entry["imdb_id"] = credit["imdb_id"]
        films.append(entry)
        new.append(entry)
    new_ids = {id(e) for e in new}
    # newest year first; brand-new films go to the top of their year
    films.sort(key=lambda f: (-int(f["year"]), 0 if id(f) in new_ids else 1))
    return films, new


def write_new_films_note(new):
    lines = ["IMDb has new credits for Sanjith Punnose. They are already on the "
             "website. The language is filled in automatically where possible; "
             "if it shows a dash, add it by hand:", ""]
    for film in new:
        url = (f" - https://www.imdb.com/title/{film['imdb_id']}/"
               if film.get("imdb_id") else "")
        lines.append(f"- {film['title']} ({film['year']}){url}")
    lines += ["", "To add or correct a language, open films.json in the repository, "
              "find the film and edit `lang`, then commit."]
    with open(NEW_FILMS_FILE, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main():
    token = os.environ.get("APIFY_TOKEN", "").strip()
    if not token:
        sys.exit("APIFY_TOKEN is not set. Add it in GitHub: Settings > Secrets "
                 "and variables > Actions > New repository secret.")

    if os.path.exists(NEW_FILMS_FILE):
        os.remove(NEW_FILMS_FILE)

    with open(FILMS_FILE, encoding="utf-8") as fh:
        data = json.load(fh)
    existing = data["films"]

    rows = fetch_rows(token)
    print(f"Apify returned {len(rows)} rows")
    sample = next((r for r in rows if str(r.get("recordType", "")).lower() == "filmography"), None)
    print("Sample filmography row:", json.dumps(sample, ensure_ascii=False)[:600])

    credits, skipped_type, skipped_year = parse_credits(rows)
    print(f"{len(credits)} feature credits found "
          f"({skipped_type} skipped as TV/short/other, {skipped_year} skipped without a year)")

    # Sanity check: IMDb should list at least most of what we already have.
    if len(credits) < max(10, int(len(existing) * 0.6)):
        sys.exit(f"Only {len(credits)} credits came back but films.json already has "
                 f"{len(existing)}. Refusing to update - the scraper output may have "
                 "changed. films.json was NOT modified.")

    films, new = merge(existing, credits)
    if films == existing:
        print("No changes - films.json is already up to date.")
        return

    data.update({
        "films": films,
        "total_films": len(films),
        "last_updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    })
    with open(FILMS_FILE, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    if new:
        write_new_films_note(new)
        print(f"Added {len(new)} new film(s):")
        for film in new:
            print(f"  + {film['title']} ({film['year']})")
    else:
        print("Updated films.json (IMDb IDs linked to existing films).")


if __name__ == "__main__":
    main()
