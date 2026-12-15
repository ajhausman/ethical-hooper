#!/usr/bin/env python3
"""Rebuild the Ethical Hooper Index data from Basketball-Reference.

What it does
  1. Gets each season's player totals page (NBA and WNBA, 14 seasons each).
  2. Keeps the raw counts (G, MP, FG, FGA, FT, FTA, PTS) in raw_seasons.csv.
  3. Rebuilds every field the page uses, with the method recovered from the
     live site (see ethical-hooper/METHOD.md in the Sports project):
       fgpct      = share of points from field goals (100 - ftpct)
       ftpct      = FT / PTS * 100
       foulPctile = percentile of FTA/FGA within the season pool
       composite  = 0.8 * fgpct + 0.2 * (100 - foulPctile)
       score      = percentile of composite within the season pool
     Season pool = every player averaging 15+ minutes. The page itself drops
     player-seasons under 10 games (NBA) or 5 (WNBA) when it loads.
  4. Writes data.js and, with --inject, swaps the new data into index.html.

Usage
  python3 build_data.py --cache html_cache --out out            # fetch + build
  python3 build_data.py --cache html_cache --offline --out out  # build from saved pages only
  python3 build_data.py ... --inject ../index.html

Basketball-Reference allows about 20 requests a minute, so fetching waits
3.5 seconds between pages and saves every page to --cache. Re-runs reuse the
cache, except for the current season, which is always fetched fresh.
"""
import argparse, csv, json, os, re, sys, time
from collections import defaultdict
from bs4 import BeautifulSoup, Comment

MIN_MPG = 15.0
N_SEASONS = 14
SEASON_KEYS = ['current'] + ['prior' if i == 1 else f'prior{i}' for i in range(1, N_SEASONS)]
URLS = {
    'nba': 'https://www.basketball-reference.com/leagues/NBA_{year}_totals.html',
    'wnba': 'https://www.basketball-reference.com/wnba/years/{year}_totals.html',
}
# Basketball-Reference has renamed some data-stat keys over the years; accept all known spellings.
STAT_ALIASES = {
    'player': ['name_display', 'player'],
    'team': ['team_name_abbr', 'team_id', 'team'],
    'pos': ['pos'],
    'g': ['games', 'g'],
    'mp': ['mp'],
    'fg': ['fg'], 'fga': ['fga'], 'ft': ['ft'], 'fta': ['fta'], 'pts': ['pts'],
    'awards': ['awards'],
}
MULTI_TEAM = re.compile(r'^(TOT|\dTM)$')


# ---------- fetching ----------

def fetch(league, year, cache, offline, current_year):
    path = os.path.join(cache, f'{league}_{year}.html')
    if os.path.exists(path) and (offline or year != current_year):
        return open(path, encoding='utf-8').read()
    if offline:
        sys.exit(f'missing cached page {path} (run without --offline to fetch it)')
    import requests
    url = URLS[league].format(year=year)
    resp = requests.get(url, headers={'User-Agent': 'ethical-hooper-data-build (personal project)'}, timeout=30)
    resp.raise_for_status()
    os.makedirs(cache, exist_ok=True)
    open(path, 'w', encoding='utf-8').write(resp.text)
    time.sleep(3.5)
    return resp.text


# ---------- parsing ----------

def cell(tr, key):
    for name in STAT_ALIASES[key]:
        td = tr.find(['td', 'th'], attrs={'data-stat': name})
        if td is not None:
            return td
    return None

def num(tr, key):
    td = cell(tr, key)
    txt = td.get_text(strip=True) if td is not None else ''
    return float(txt) if txt not in ('', None) else 0.0

def find_totals_table(html):
    soup = BeautifulSoup(html, 'lxml')
    table = soup.find('table', id=re.compile('totals'))
    if table is None:  # some pages ship tables inside HTML comments
        for c in soup.find_all(string=lambda s: isinstance(s, Comment) and 'totals' in s):
            table = BeautifulSoup(c, 'lxml').find('table', id=re.compile('totals'))
            if table is not None:
                break
    if table is None:
        raise ValueError('no totals table found')
    return table

def parse_season(html):
    """Returns one dict per player-season. Traded players collapse to their
    combined row, with every team they played for joined A-Z by '/'."""
    table = find_totals_table(html)
    out, order = {}, []
    for tr in table.find('tbody').find_all('tr'):
        if 'thead' in (tr.get('class') or []):
            continue
        ptd = cell(tr, 'player')
        if ptd is None or not ptd.get_text(strip=True):
            continue
        name = ptd.get_text(strip=True).rstrip('*')
        pid = ptd.get('data-append-csv') or (ptd.a['href'].split('/')[-1].split('.')[0] if ptd.a else name)
        team = cell(tr, 'team').get_text(strip=True) if cell(tr, 'team') is not None else ''
        stats = {k: num(tr, k) for k in ('g', 'mp', 'fg', 'fga', 'ft', 'fta', 'pts')}
        awards_td = cell(tr, 'awards')
        awards = awards_td.get_text(',', strip=True) if awards_td is not None else ''
        pos_td = cell(tr, 'pos')
        pos = pos_td.get_text(strip=True) if pos_td is not None else ''
        if pid not in out:
            out[pid] = {'id': pid, 'player': name, 'teams': [], 'pos': pos, 'awards': awards, **stats}
            order.append(pid)
            if MULTI_TEAM.match(team):
                continue  # combined row: team list comes from the rows below it
            out[pid]['teams'].append(team)
        else:  # a single-team row under a combined row: stats already counted
            if team and not MULTI_TEAM.match(team) and team not in out[pid]['teams']:
                out[pid]['teams'].append(team)
            if awards and awards not in out[pid]['awards']:
                out[pid]['awards'] = ','.join(filter(None, [out[pid]['awards'], awards]))
    rows = [out[p] for p in order]
    for r in rows:
        r['team'] = '/'.join(sorted(r['teams']))
    return rows


# ---------- scoring ----------

def pctile(values):
    """Percentile = (number of values <= x) / n * 100, rounded to 0.1.
    Matches the stored data: the best gets 100.0, the worst 1/n * 100."""
    srt = sorted(values)
    n = len(srt)
    import bisect
    return [round(bisect.bisect_right(srt, v) / n * 100, 1) for v in values]

def position_bucket(pos):
    first = pos.split('-')[0].split(',')[0].strip().upper()
    if first.endswith('G') or first == 'G':
        return 'Guard'
    if first == 'C':
        return 'Center'
    return 'Forward' if first else None

def score_pool(rows):
    """rows: dicts with raw counts. Adds mpg, ppg, fgpct, ftpct, foulPctile, score,
    teamRank, teamSize. Drops players under the minutes cut or with no points or shots."""
    pool = []
    for r in rows:
        if r['g'] <= 0 or r['pts'] <= 0 or r['fga'] <= 0:
            continue
        mpg = r['mp'] / r['g']
        if mpg < MIN_MPG:
            continue
        ftpct = r['ft'] / r['pts'] * 100
        pool.append({**r, 'mpg': mpg, 'ppg': r['pts'] / r['g'], 'ftpct': ftpct,
                     'fgpct': 100 - ftpct, 'ftaRate': r['fta'] / r['fga']})
    if not pool:
        return []
    fouls = pctile([r['ftaRate'] for r in pool])
    for r, f in zip(pool, fouls):
        r['foulPctile'] = f
    comps = [0.8 * r['fgpct'] + 0.2 * (100 - r['foulPctile']) for r in pool]
    for r, s in zip(pool, pctile(comps)):
        r['score'] = s
    pool.sort(key=lambda r: -r['score'])
    by_team = defaultdict(list)
    for r in pool:
        by_team[r['team']].append(r)
    for members in by_team.values():
        for i, r in enumerate(members):
            r['teamRank'], r['teamSize'] = i + 1, len(members)
    return pool

def page_row(r):
    return {'player': r['player'], 'team': r['team'], 'g': int(r['g']),
            'mpg': round(r['mpg'], 1), 'ppg': round(r['ppg'], 1),
            'ftpct': round(r['ftpct'], 1), 'fgpct': round(r['fgpct'], 1),
            'foulPctile': r['foulPctile'], 'score': r['score'],
            'teamRank': r['teamRank'], 'teamSize': r['teamSize']}

def build_avg(season_pools):
    """Avg pseudo-season: sums each player's counts across the seasons where they
    made the pool (so stats come out games-weighted), then re-scores that pool fresh."""
    agg = {}
    for pool in season_pools:
        for r in pool:
            a = agg.setdefault(r['id'], {'id': r['id'], 'player': r['player'], 'teams': set(),
                                         'g': 0, 'mp': 0, 'fg': 0, 'fga': 0, 'ft': 0, 'fta': 0, 'pts': 0})
            a['player'] = a['player'] if a['g'] else r['player']
            a['teams'].update(r['team'].split('/'))
            for k in ('g', 'mp', 'fg', 'fga', 'ft', 'fta', 'pts'):
                a[k] += r[k]
    rows = []
    for a in agg.values():
        a['team'] = '/'.join(sorted(a['teams']))
        rows.append(a)
    return score_pool(rows)


# ---------- output ----------

def season_label(league, year):
    return f'{year - 1}-{str(year)[-2:]}' if league == 'nba' else str(year)

def build(args):
    raw_out, data, labels, pos_map, all_stars = [], {}, {}, {}, {}
    for league, cur in (('nba', args.nba_year), ('wnba', args.wnba_year)):
        data[league], labels[league], pos_map[league], all_stars[league] = {}, {}, {}, {}
        pools = []
        years = [cur - i for i in range(N_SEASONS)]
        for key, year in zip(SEASON_KEYS, years):
            rows = parse_season(fetch(league, year, args.cache, args.offline, cur))
            for r in rows:
                raw_out.append({'league': league, 'season': season_label(league, year), 'id': r['id'],
                                'player': r['player'], 'team': r['team'], 'pos': r['pos'], 'awards': r['awards'],
                                **{k: int(r[k]) for k in ('g', 'mp', 'fg', 'fga', 'ft', 'fta', 'pts')}})
            pool = score_pool(rows)
            pools.append(pool)
            data[league][key] = [page_row(r) for r in pool]
            labels[league][key] = season_label(league, year)
            stars = sorted({r['player'] for r in pool if re.search(r'(^|,)\s*AS\b', r['awards'])})
            if stars:
                all_stars[league][key] = stars
            print(f'{league} {labels[league][key]}: {len(rows)} players, {len(pool)} in pool, {len(stars)} All-Stars')
        # positions: one label per player, most recent season wins
        for pool in reversed(pools):
            for r in pool:
                b = position_bucket(r['pos'])
                if b:
                    pos_map[league][r['player']] = b
        if not all_stars[league] and args.inject:
            # Basketball-Reference's WNBA pages have no Awards column, so keep the
            # All-Star lists already on the page for this league.
            all_stars[league] = existing_all_stars(args.inject).get(league, {})
            if 'avg' in all_stars[league]:
                del all_stars[league]['avg']
            print(f'{league}: no All-Stars on the stats pages, kept {len(all_stars[league])} seasons from the current page')
        avg = build_avg(pools)
        data[league]['avg'] = [page_row(r) for r in avg]
        labels[league]['avg'] = f'Avg ({N_SEASONS}yr)'
        if all_stars[league]:
            all_stars[league]['avg'] = sorted(set().union(*all_stars[league].values()))
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, 'raw_seasons.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(raw_out[0].keys()))
        w.writeheader()
        w.writerows(raw_out)
    js = {
        'RAW_DATA': '{\n' + ',\n'.join(
            f'  {lg}: {{ ' + ', '.join(f'{k}: {json.dumps(v)}' for k, v in data[lg].items()) + ' }'
            for lg in data) + '\n}',
        'PLAYER_POS': json.dumps(pos_map),
        'ALL_STARS_RAW': json.dumps(all_stars),
    }
    with open(os.path.join(args.out, 'data.js'), 'w', encoding='utf-8') as f:
        for name, val in js.items():
            f.write(f'const {name} = {val};\n')
    if args.inject:
        inject(args.inject, js, labels)
    return data

def existing_all_stars(path):
    html = open(path, encoding='utf-8').read()
    m = re.search(r'const ALL_STARS_RAW = (.*?);\n', html)
    if not m:
        return {}
    # The page writes the league keys without quotes (nba: {...}); quote them for JSON.
    return json.loads(re.sub(r'([{,]\s*)(nba|wnba)\s*:', r'\1"\2":', m.group(1)))

def inject(path, js, labels):
    html = open(path, encoding='utf-8').read()
    start = html.index('const RAW_DATA = ')
    end = html.index('\n};', start) + 3
    html = html[:start] + f"const RAW_DATA = {js['RAW_DATA']};" + html[end:]
    for name in ('PLAYER_POS', 'ALL_STARS_RAW'):
        html = re.sub(rf'const {name} = .*?;\n', lambda m: f'const {name} = {js[name]};\n', html, count=1)
    for lg in ('nba', 'wnba'):
        new = '  ' + lg + ': { ' + ', '.join(f"{k}: '{v}'" for k, v in labels[lg].items()) + ' }'
        html = re.sub(rf"(const SEASON_LABELS = \{{\n(?:.*\n)*?)  {lg}: \{{[^\n]*\}}", lambda m: m.group(1) + new, html, count=1)
    open(path, 'w', encoding='utf-8').write(html)
    print(f'updated {path}')

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--nba-year', type=int, default=2026, help='season end year of the newest NBA season')
    ap.add_argument('--wnba-year', type=int, default=2026)
    ap.add_argument('--cache', default='html_cache')
    ap.add_argument('--out', default='out')
    ap.add_argument('--offline', action='store_true')
    ap.add_argument('--inject', help='path to index.html to update in place')
    build(ap.parse_args())
