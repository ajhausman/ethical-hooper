#!/usr/bin/env python3
"""Safety check run before the nightly refresh saves new data.

Compares a newly built data file with the previous one and fails (exit 1) if
any season lost more than 20% of its players or vanished, so a broken page
fetch can never wipe data off the live site.

Usage: python3 tools/check_data.py OLD_DATA_JS NEW_DATA_JS
"""
import json, re, sys

def season_counts(path):
    text = open(path, encoding='utf-8').read()
    body = text[text.index('const RAW_DATA = ') + len('const RAW_DATA = '):]
    body = body[:body.index('\n};') + 2]
    body = re.sub(r'(\b(?:nba|wnba|current|prior\d*|avg)\b)\s*:', r'"\1":', body)
    data = json.loads(body)
    return {(lg, key): len(rows) for lg, seasons in data.items() for key, rows in seasons.items()}

old, new = season_counts(sys.argv[1]), season_counts(sys.argv[2])
problems = []
for k, n in old.items():
    if k not in new:
        problems.append(f'{k[0]} {k[1]}: missing in new data')
    elif new[k] < 0.8 * n:
        problems.append(f'{k[0]} {k[1]}: {n} players before, {new[k]} now')
for p in problems:
    print('PROBLEM', p)
print('ok' if not problems else f'{len(problems)} problem(s); not saving')
sys.exit(1 if problems else 0)
