#!/usr/bin/env python3
"""Record one run of the basin in headless Chrome.   python3 run.py <run> "<page params>" [secs] ["<h_ params>"]
  python3 run.py base "" 387                 the page as it is, the whole stored feed (129 frames x 3 s)
  python3 run.py slow "" 230 h_cad=4.5       the same feed poured as a slow spring pours it
The page is opened as the web shows it (the water fills the window), alone (?solo, no reservoir)."""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.request
import serve
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
DSF = float(os.environ.get('BASIN_DSF', '1'))           # device pixel ratio of the headless window (1: the black paper's runs)
NAME = re.compile(r'^[\w-][\w.-]*$')                    # a run's name is one folder under runs/: no separators, never '.' or '..'
def wait(name, d, t0, chrome):                          # until the page posts its meta.json; loud when the page says it stopped, it never starts, Chrome dies or it runs past 30 min
    meta, log = os.path.join(d, 'meta.json'), os.path.join(d, 'log.txt')
    while True:
        time.sleep(2)
        if os.path.exists(meta): return
        said = [l for l in open(log).read().splitlines() if l.startswith('stopped: ')] if os.path.exists(log) else []
        if said: raise SystemExit(f'{name}: {said[0]}')
        if chrome.poll() is not None: raise SystemExit(f'{name}: Chrome exited ({chrome.returncode}) before the run finished')
        n = len([f for f in os.listdir(d) if f.startswith('c')]) if os.path.isdir(d) else 0
        if n == 0 and time.time() - t0 > 40: raise SystemExit(f'{name}: no captures after 40 s' + (': ' + open(log).read() if os.path.exists(log) else ''))
        if time.time() - t0 > 1800: raise SystemExit(f'{name}: timed out at {n} captures')
def fingerprint():                                      # what a recording depends on besides its query: everything the server hands the page, and the scale
    h = hashlib.sha256(serve.page().encode()); h.update(open(os.path.join(serve.HERE, 'harness.js'), 'rb').read())
    h.update(json.dumps(serve.kinds()).encode())        # each frame's kind and words (data.js)
    for f in sorted(os.listdir(serve.FEED)): h.update(f.encode()); h.update(open(os.path.join(serve.FEED, f), 'rb').read())   # the frames themselves: 129 x ~190 KB
    h.update(str(DSF).encode()); return h.hexdigest()[:16]
def query(name, params='', secs=387, extra=''):         # the page's query for a run: meta.json keeps it, so a sweep can tell a recording made with other settings
    return f'?spring=/feed/&solo&reservoir=off&h_run={name}&h_secs={secs}' + ''.join('&' + x for x in (params, extra) if x)
def run(name, params='', secs=387, extra='', size=(1200, 900)):
    if not NAME.match(name): raise SystemExit(f'{name!r}: a run name is one folder name (letters, digits, - _ .); nothing recorded')
    if not os.path.isdir(serve.FEED): raise SystemExit(f'no stored feed at {serve.FEED} (it lives outside git: set BASIN_FEED); nothing recorded')
    serve.start(); at = f'http://127.0.0.1:{serve.PORT}/p/now.html'
    if urllib.request.urlopen(at).read().decode() != serve.page(): raise SystemExit(f'port {serve.PORT} is held by a server with another page than this checkout\'s verse/sync.html (set BASIN_PORT); nothing recorded')
    d = os.path.join(serve.RUNS, name); shutil.rmtree(d, ignore_errors=True)
    url = at + query(name, params, secs, extra)
    prof = tempfile.mkdtemp(prefix='basin-chrome-')
    pr = subprocess.Popen([CHROME, '--headless=new', f'--user-data-dir={prof}', '--use-angle=metal', '--enable-gpu', '--no-first-run', '--mute-audio',
                           f'--window-size={size[0]},{size[1]}', f'--force-device-scale-factor={DSF}', '--disable-background-timer-throttling', url],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t0 = time.time()
    try: wait(name, d, t0, pr)
    finally:
        pr.terminate(); time.sleep(0.5); shutil.rmtree(prof, ignore_errors=True)
    m = json.load(open(os.path.join(d, 'meta.json'))); m['code'] = fingerprint(); m['day'] = time.strftime('%Y-%m-%d'); json.dump(m, open(os.path.join(d, 'meta.json'), 'w')); log = os.path.join(d, 'log.txt'); print(f"{name}: {len(m['rows'])} captures, {m['secs']} s of basin in {time.time() - t0:.0f} s  ({m['w']}x{m['h']} @{m['dpr']})", flush=True)
    if os.path.exists(log): print(f'{name}: the page logged: ' + open(log).read().strip(), flush=True)
    return m
if __name__ == '__main__':
    a = sys.argv[1:]; run(a[0], a[1] if len(a) > 1 else '', int(a[2]) if len(a) > 2 else 387, a[3] if len(a) > 3 else '')
