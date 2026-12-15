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
- The "Avg" view adds up each player's counts over every tracked season and scores the totals. The NBA has 15 seasons, from 2012-13 to 2026-27. The WNBA has 14, from 2013 to 2026.
- The NBA 2026-27 season is still being played. It is marked "(in progress)" in the season pickers, its suggested games filter is half of the most games anyone has played so far (never above the normal 41), and the daily challenge skips it.
- In the Rankings tab, click a player's name to see a card for that season.

## The two games

**Rank the Hoopers.** You get a few players. Put them in order, from most to least ethical. Grading looks at how far off you are, not just whether the order is right. You can add confidence stars to a pick. The daily challenge uses the same 5 players for everyone each day (midnight Eastern).

**1v1 Showdown.** Pick which of two players is more ethical. There are three ways to play: anchor, duels, and random. You can play a fixed number of rounds or play sudden death.

## Where the data comes from

All stats come from [Basketball-Reference](https://www.basketball-reference.com/). The script reads each season's totals page and keeps games, minutes, field goals, free throws and points.

Players are linked across seasons by their Basketball-Reference id, not by name, because two players can share a name. In `data/data.js`:

- every row in `RAW_DATA` has an `id` (for example `jamesle01`) next to the `player` name, which is what the page shows
- `PLAYER_POS` maps player id to Guard, Forward or Center
- `ALL_STARS_RAW` lists player ids for each season

The page still loads an older data file that has no ids. It falls back to matching by name until the data is rebuilt.

## How to rebuild the data

The script is `tools/build_data.py`. It needs Python 3 plus `requests`, `beautifulsoup4` and `lxml`.

```
pip install requests beautifulsoup4 lxml

# fetch the pages and build
python3 tools/build_data.py --cache html_cache --out out

# build from saved pages only, no network
python3 tools/build_data.py --cache html_cache --offline --out out

# set how many seasons each league tracks (these are the defaults), and which are still being played
python3 tools/build_data.py --cache html_cache --out out --nba-seasons 15 --wnba-seasons 14 --in-progress nba:current

# write the page data somewhere other than data/data.js, to review it first
python3 tools/build_data.py --cache html_cache --out out --data-file rebuilt/data.js
```

Notes:

- When the 2026-27 season ends, rebuild with `--in-progress none` so the page stops marking it and the daily challenge can use it.
- Basketball-Reference allows about 20 requests a minute. The script waits 3.5 seconds between pages and saves every page in the cache folder.
- Re-runs reuse the cache. The current season is always fetched fresh.
- By default the script overwrites `data/data.js`, the file the page loads. Use `--data-file` to write a copy instead.
- WNBA All-Stars are not on Basketball-Reference's WNBA pages, so the script keeps the ones already in the data file it writes to. Entries that are still names (from an older file) are matched to player ids by name, ignoring accents and punctuation. Seed a copy from `data/data.js` before using `--data-file`.

### The GitHub Action

`.github/workflows/rebuild-data.yml` runs the same script. It runs by hand (Actions tab, "Run workflow") or when you push to the `rebuild-2026-12` branch.

Right now it is a test run. It writes the rebuilt data to `rebuilt/data.js`, a copy seeded from `data/data.js`, and pushes `out/` and `rebuilt/data.js` to the `rebuild-output` branch for review. It also uploads them as an artifact for 14 days. It does not change `data/data.js`, `index.html` or the live site. To update the site, check the output, then copy `rebuilt/data.js` over `data/data.js` and commit it. `index.html` does not need to change.

## Repo layout

- `index.html`: the site's page and code.
- `data/data.js`: the player data the page loads. Generated by `tools/build_data.py`; do not edit by hand.
- `tools/build_data.py`: rebuilds the data from Basketball-Reference.
- `.github/workflows/rebuild-data.yml`: the test-run rebuild described above.
- `og-image.png`: the preview picture shown when the link is shared.
- `README.md`: this file.
