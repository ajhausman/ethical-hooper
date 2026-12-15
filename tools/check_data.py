#!/usr/bin/env python3
"""Safety check run before the nightly refresh saves new data.

Compares a newly built data file with the previous one, season by season name
(so "2025-26" is compared with "2025-26" even after a new season shifts the
slots), and fails (exit 1) if a season in both files lost more than 20% of its
players or a league lost more than 20% overall. A broken page fetch can then
never wipe data off the live site. Seasons that are new, or that dropped off
the oldest end, are fine.

Files with and without player ids both work. If the new file has ids, every row
must have one (a half-written id column is reported as a problem).

Usage: python3 tools/check_data.py OLD_DATA_JS NEW_DATA_JS
"""
import json, re, sys

def load(path, name):
    text = open(path, encoding='utf-8').read()
    body = text[text.index(f'const {name} = ') + len(f'const {name} = '):]
    body = body[:body.index('\n};') + 2] if name == 'RAW_DATA' else body[:body.index(';\n')]
    body = re.sub(r'(\b(?:nba|wnba|current|prior\d*|avg)\b)\s*:', r'"\1":', body)
    return json.loads(body if name == 'RAW_DATA' else body.replace("'", '"'))

def season_counts(path):
    data = load(path, 'RAW_DATA')
    try:
        labels = load(path, 'SEASON_LABELS')
    except ValueError:  # older files had no labels: compare by slot instead
        labels = {lg: {k: k for k in seasons} for lg, seasons in data.items()}
    return {(lg, labels[lg][key]): len(rows) for lg, seasons in data.items() for key, rows in seasons.items() if key != 'avg'}

def missing_ids(path):
    data = load(path, 'RAW_DATA')
    rows = [r for seasons in data.values() for rs in seasons.values() for r in rs]
    return sum(1 for r in rows if not r.get('id')), len(rows)

old, new = season_counts(sys.argv[1]), season_counts(sys.argv[2])
problems = []
for k, n in old.items():
    if k in new and new[k] < 0.8 * n:
        problems.append(f'{k[0]} {k[1]}: {n} players before, {new[k]} now')
for lg in {k[0] for k in old}:
    before = sum(n for k, n in old.items() if k[0] == lg)
    after = sum(n for k, n in new.items() if k[0] == lg)
    if after < 0.8 * before:
        problems.append(f'{lg}: {before} player-seasons before, {after} now')
bad, total = missing_ids(sys.argv[2])
if 0 < bad < total:
    problems.append(f'{bad} of {total} rows have no player id')
for p in problems:
    print('PROBLEM', p)
print('ok' if not problems else f'{len(problems)} problem(s); not saving')
sys.exit(1 if problems else 0)
