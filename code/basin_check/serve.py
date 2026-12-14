#!/usr/bin/env python3
"""Feed server for the basin recorder: serves verse/sync.html with harness.js injected, a stored feed,
and takes the captures the page posts back.   python3 serve.py   (run.py starts it when it is not up)
  /p/now.html      verse/sync.html as it is in this checkout
  /feed/fNNN.jpg   the stored feed                          /kinds.json   per frame: dream / waypoint / glide, words
  POST /cap?run=&n=   one capture                           POST /done?run=   the run's meta (runs/<run>/meta.json)
The feed is outside git: BASIN_FEED, or _order_tests/timelapse/A in this checkout, with data.js beside the folder.
Captures land in BASIN_RUNS, or runs/ beside this file (ignored by git)."""
import json, os, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
FEED = os.path.abspath(os.environ.get('BASIN_FEED', os.path.join(ROOT, '_order_tests', 'timelapse', 'A')))
RUNS = os.path.abspath(os.environ.get('BASIN_RUNS', os.path.join(HERE, 'runs')))
PORT = int(os.environ.get('BASIN_PORT', 4193))
PAGE_SCRIPT = '<script>\n(() => {'                      # where the page's own script opens: the harness goes in just before it
def kinds():
    s = open(os.path.join(os.path.dirname(FEED), 'data.js')).read(); d = json.loads(s[s.index('{'):s.rindex('}') + 1])['variants'][os.path.basename(FEED)]
    out = []
    for f in d['frames']:
        k = d['knots'][f['knot']]; nxt = d['knots'][min(f['knot'] + 1, len(d['knots']) - 1)]
        out.append({'kind': (k['kind'] if f['i'] == 0 else 'glide'), 'words': (k if f['i'] == 0 else nxt).get('words', '')})
    return out
def page():
    html = open(os.path.join(ROOT, 'verse', 'sync.html')).read()
    assert html.count(PAGE_SCRIPT) >= 1, 'verse/sync.html has no place to inject the harness'
    return html.replace(PAGE_SCRIPT, '<script src="/harness.js"></script>\n' + PAGE_SCRIPT, 1)
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body, ctype, code=200):
        self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        p = urlparse(self.path).path
        try:
            if p == '/p/now.html': return self.send(page().encode(), 'text/html')
            if p == '/harness.js': return self.send(open(os.path.join(HERE, 'harness.js'), 'rb').read(), 'text/javascript')
            if p == '/kinds.json': return self.send(json.dumps(kinds()).encode(), 'application/json')
            if p.startswith('/feed/'): return self.send(open(os.path.join(FEED, os.path.basename(p)), 'rb').read(), 'image/jpeg')
        except (OSError, KeyError, ValueError, AssertionError) as e: return self.send(f'{type(e).__name__}: {e}'.encode(), 'text/plain', 404)   # the page logs a missing feed or kinds.json to the run's log.txt
        self.send(b'not found', 'text/plain', 404)
    def do_POST(self):
        u = urlparse(self.path); q = parse_qs(u.query); body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        d = os.path.join(RUNS, os.path.basename(q.get('run', ['x'])[0])); os.makedirs(d, exist_ok=True)
        if u.path == '/cap': open(os.path.join(d, f"c{int(q['n'][0]):04d}.jpg"), 'wb').write(body)
        elif u.path == '/done': open(os.path.join(d, 'meta.json'), 'wb').write(body)
        elif u.path == '/log': open(os.path.join(d, 'log.txt'), 'ab').write(body + b'\n')
        self.send(b'ok', 'text/plain')
def start():                                              # the server on a thread of the caller's process; False when the port is taken (a server already up)
    try: srv = ThreadingHTTPServer(('127.0.0.1', PORT), H)
    except OSError: return False
    threading.Thread(target=srv.serve_forever, daemon=True).start(); return True
if __name__ == '__main__':
    ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
