#!/usr/bin/env python3
"""Record a list of basin configs one at a time, then score them (never both at once: the scorer is heavy).
  python3 sweep.py table                          the layer table in this folder's README and its six-minute pair
  python3 sweep.py <secs> name=params ...         any configs; params are the page's own, e.g. 'old=bloom=0&bubr=1'
A run already recorded with the same query, page, harness and feed (meta.json keeps the query and their fingerprint) is not
recorded again; any change records it again. BASIN_SPRING=<a live spring's now.json>: the sweep
stops before a recording if that spring has gone quiet, by the page's own rule for a spring that stopped."""
import json, os, sys, time
import run, score, serve
OLD = 'bloom=0&bubr=1'                                   # the water as it was before the bloom: the page's own switch
TABLE = [('water', 200, OLD + '&glass=0&bubbles=0&fold=0'), ('glass', 200, OLD + '&bubbles=0&fold=0'), ('folds', 200, OLD + '&bubbles=0'),
         ('bubbles', 200, OLD), ('bubbles_seed7', 200, OLD + '&h_seed=7'), ('bubbles_seed99', 200, OLD + '&h_seed=99'),   # three recordings that differ in where the bubbles land
         ('bloom', 200, ''), ('before387', 387, OLD), ('after387', 387, '')]
def spring_awake():
    f = os.environ.get('BASIN_SPRING')
    if not f: return
    j = json.load(open(f)); age = time.time() - j['t']; every = max(0.6, min(8, float(j['every'])))   # verse/sync.html: live.every (clamped) and STALE()
    if age > max(20, 8*every): sys.exit(f"the spring's last frame is {age:.0f} s old at {j['every']} s a frame: stopped before the next recording")
if __name__ == '__main__':
    a = sys.argv[1:]
    if not (a == ['table'] or (len(a) > 1 and a[0].isdigit() and all('=' in x for x in a[1:]))): sys.exit(__doc__)
    code = run.fingerprint()
    todo = TABLE if a == ['table'] else [(x.split('=', 1)[0], int(a[0]), x.split('=', 1)[1]) for x in a[1:]]
    for name, secs, params in todo:
        meta = os.path.join(serve.RUNS, name, 'meta.json')
        old = json.load(open(meta)) if os.path.exists(meta) else {}
        if old.get('url') == run.query(name, params, secs) and old.get('code') == code: continue
        spring_awake(); run.run(name, params, secs)
    for name, _, _ in todo: score.score(name)
