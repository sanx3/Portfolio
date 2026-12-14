# Sanjith Punnose – Portfolio

A static portfolio site (GitHub Pages) whose filmography follows IMDb automatically.

## How the auto-update works

```
every day  ->  GitHub Action  ->  Apify IMDb scraper  ->  films.json  ->  website
```

* `index.html` reads `films.json` every time the page opens.
* The GitHub Action (`.github/workflows/update-films.yml`) runs daily, asks an
  Apify IMDb scraper for your filmography (`nm15360041`) and updates `films.json`.
* Films already in `films.json` keep what you typed.
* A **new** film is added automatically. A second step checks its **original
  language** on **TMDB** (free movie database) and fills that in. If TMDB does
  not know it, the language shows "—" until you add it in `films.json`.
* A GitHub **Issue** is opened listing the new films.
* Nothing is ever deleted. If the scraper returns something strange the run
  fails (GitHub emails you) and `films.json` is left untouched.

## One-time setup (about 10 minutes)

### 1. Apify account + token
1. Sign up at https://apify.com (free plan).
2. Open **Settings → API & integrations** and copy your **Personal API token**.

### 2. Put the token in GitHub (never inside the code)
1. Your repository → **Settings → Secrets and variables → Actions**.
2. **New repository secret** → Name: `APIFY_TOKEN` → Value: the token → **Add secret**.

### 2b. TMDB key (only used to find each new film's language)
1. Create a free account at https://www.themoviedb.org
2. Open **Settings → API** and request an API key (choose "Developer", personal use).
3. In GitHub add another secret: Name `TMDB_API_KEY`, Value = your **API Key**.
   (If you skip this, the sync still works – details are just left blank.)

### 3. Upload the files
Upload everything in this folder to the repository root, keeping the folders:
`index.html`, `films.json`, `scraper/fetch_imdb.py`, `scraper/enrich_tmdb.py`,
`.github/workflows/update-films.yml`.
(The `.github` folder is hidden on some computers – make sure it is included.)

### 4. Run it once by hand
1. Repository → **Actions** tab → **Sync IMDb filmography** → **Run workflow**.
2. Open the run and read the log. You should see the number of credits found.
3. The first run may add a few films that are on IMDb but not yet on the site
   (or link IMDb IDs to existing ones). Review `films.json` afterwards.

## Cost
The scraper charges per result (about **$0.49 per 1,000 rows** at the time of writing).
One daily run is roughly 50 rows, i.e. a few cents per month. Apify's free plan
includes a monthly usage credit – check their pricing page for the current amount.

## If something stops working
* **Run fails with "refusing to update"**: the scraper's output format changed.
  Nothing was broken on the site. The script prints a sample row in the log –
  that is what is needed to fix it.
* **Other scrapers**: the actor name is one line at the top of
  `scraper/fetch_imdb.py` (`ACTOR = ...`).
* GitHub pauses scheduled workflows in a public repo after ~60 days without any
  repository activity. If that ever happens, press **Enable workflow** in the
  Actions tab.

## Editing details by hand
Open `films.json`, find the film and edit (the site shows year, title and language):

```json
{ "year": 2026, "title": "New Movie", "lang": "Malayalam" }
```
