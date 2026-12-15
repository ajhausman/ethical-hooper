# Ethical Hooper Index

A small website that ranks basketball players by how "ethical" their scoring is. Live site: https://ajhausman.github.io/ethical-hooper/

The page covers the NBA and the WNBA. It is one HTML file, so it runs on GitHub Pages with no server.

## What "ethical" means here

The idea is simple. A player who scores mostly from field goals, and who doesn't lean on free throws, scores higher.

Each player-season gets a score from 0 to 100:

1. Find the share of the player's points that came from field goals.
2. Find the player's free throw attempts per field goal attempt (FTA/FGA). Rank it against the rest of that season. A lower rate is better.
3. Combine them: 80% field goal share, plus 20% for a low free throw rate.
4. Turn that number into a percentile. That percentile is the score.

More details:

- Each season is scored on its own. The pool is every player who averaged 15 or more minutes per game that season.
- The page hides player-seasons with fewer than 10 games (NBA) or 5 games (WNBA).
- The scores in a table are re-ranked live among the players shown. Change a filter and the scores change.
- The "Avg" view adds up each player's counts over 14 seasons and scores the totals. The NBA runs from 2012-13 to 2025-26. The WNBA runs from 2013 to 2026.
- In the Rankings tab, click a player's name to see a card for that season.

## The two games

**Rank the Hoopers.** You get a few players. Put them in order, from most to least ethical. Grading looks at how far off you are, not just whether the order is right. You can add confidence stars to a pick. The daily challenge uses the same 5 players for everyone each UTC day.

**1v1 Showdown.** Pick which of two players is more ethical. There are three ways to play: anchor, duels, and random. You can play a fixed number of rounds or play sudden death.

## Where the data comes from

All stats come from [Basketball-Reference](https://www.basketball-reference.com/). The script reads each season's totals page and keeps games, minutes, field goals, free throws and points.

## How to rebuild the data

The script is `tools/build_data.py`. It needs Python 3 plus `requests`, `beautifulsoup4` and `lxml`.

```
pip install requests beautifulsoup4 lxml

# fetch the pages and build
python3 tools/build_data.py --cache html_cache --out out

# build from saved pages only, no network
python3 tools/build_data.py --cache html_cache --offline --out out

# also write the new data into a copy of the page
python3 tools/build_data.py --cache html_cache --out out --inject path/to/index.html
```

Notes:

- Basketball-Reference allows about 20 requests a minute. The script waits 3.5 seconds between pages and saves every page in the cache folder.
- Re-runs reuse the cache. The current season is always fetched fresh.
- `--inject` edits the file you point it at. Point it at a copy if you want to review first.

### The GitHub Action

`.github/workflows/rebuild-data.yml` runs the same script. It runs by hand (Actions tab, "Run workflow") or when you push to the `rebuild-2026-12` branch.

Right now it is a test run. It works on a copy of `index.html` and uploads the results as a downloadable artifact for 14 days. It does not change `index.html` in the repo or the live site. To update the site, download the artifact, check it, and commit the new page yourself.

## Repo layout

- `index.html`: the whole site. The player data is inside it.
- `tools/build_data.py`: rebuilds the data from Basketball-Reference.
- `.github/workflows/rebuild-data.yml`: the test-run rebuild described above.
- `og-image.png`: the preview picture shown when the link is shared.
- `README.md`: this file.
