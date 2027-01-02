#!/usr/bin/env python3
# the spring: the water. A GPU dreams forever, and every basin drinks from it. Stop it, and the water stops.
#
# Each dream: a new prompt in the grammar of the Midjourney recipe (vanitas [flower, skull, soap bubble]), never the same
# words twice until all of them have been dreamed; dreamed out of the last dream, pulled back toward one of her vanitas
# images (her vanitas moodboard, source/moodboard/; her eight stills if it is missing) so the taste stays hers. On the way from
# one dream to the next the spring dreams three more places (waypoints, on a curve bent toward a third of her images), then
# glides through all of them on one smooth latent path (Catmull-Rom, the walk of loop_dream.py; the waypoints share the noise
# of the dream they lead to): forms melt and re-form instead of ghosting. Every frame is decoded from that path, graded once with the palette lock
# the sources were graded with (harmonize.py), and made 2560 x 1920 by Real-ESRGAN on the Neural Engine (upscale.py), with a
# 1280 x 960 copy for small screens. Frames are poured at an even pace into spring_feed/ (outside git) beside now.json; the
# basin pours whatever is newest.
#
# Midjourney, by hand: an image Kat makes on midjourney.com and downloads into source/mj_inbox/ becomes the next dream instead
# of one the spring would dream. The walk heads to it, it joins the taste, and the words shown are the prompt in its own
# metadata, before the first --parameter. The spring only reads that folder (Midjourney allows no automation, so nothing here
# calls it): it never moves, renames or deletes a file there, and spring_feed/state.json remembers which ones it has used.
#
#   caffeinate -i python3 code/spring.py        dream forever; veritas, the web basin, is at http://127.0.0.1:8770/
#   python3 code/spring.py --sheet 8            eight dreams on one contact sheet and one walk, timed, then stop
#   python3 code/spring.py --dry                serve veritas with no GPU: the water off
#   --public                                    and open it to everyone: a Cloudflare quick tunnel from this Mac (no account;
#                                               the address is printed, and changes each time); needs cloudflared. Each new
#                                               address is written to verse/spring.json with spring_feed/github_token, or gh
#                                               (SPRING_POINTER=0: don't). The tunnel is watched: when Cloudflare drops it,
#                                               cloudflared alone is started again and the new address written; the dream goes on
#   --log FILE                                  write all of this to FILE, kept under about 4 MB (FILE.1 holds the part before)
#   --lan                                       let the sink on the same network drink (binds 0.0.0.0)
#   --faces                                     load the face adapter, for a sink with a camera (it doubles the GPU memory held);
#                                               sink.sh install starts the spring with it, sink.sh spring without
#   --inbox DIR                                 take Midjourney images from DIR instead of source/mj_inbox/
# Unused since 8 Dec 2026: the sink as built has no camera, and veritas runs with ?sink&key=<spring_feed/key>. With ?camera added, a camera sends a frame every 2 s; when it holds a face,
# that face is the omni reference for the dreams (IP-Adapter, the open-model way to do Midjourney's --oref): the walk cuts to a dream of them
# at once, and keeps dreaming them while they stay. Faces are found, made silver, used in memory, never written to disk.
import argparse, glob, hashlib, html, http.server, io, itertools, json, math, os, queue, random, re, secrets, sys, threading, time
from types import SimpleNamespace as Knot              # a place on the path: a latent, and the words shown on the way to it
class Cut(Exception): pass                              # the walk turns where it is: someone came to the sink, or left
def say(*a): print(time.strftime('%m-%d %H:%M:%S'), *a, flush=True)   # every line says when: the log is how a stall or a restart is dated afterwards
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
FEED = os.path.join(ROOT, 'spring_feed')
PAGE = os.path.join(ROOT, 'verse', 'sync.html')
INBOX = os.path.join(ROOT, 'source', 'mj_inbox')
TASTE = [os.path.join(ROOT, 'source', 'moodboard', '*.webp'), os.path.join(ROOT, 'source', 'veritas', '*.png')]  # the first that has any
SEQ = r'\d{6}|[1-9]\d{6,}'                       # a frame's number exactly as f'{seq:06d}' writes it: six digits, more only past 999,999
FRAME = re.compile(rf'f({SEQ})(_s)?\.jpg')         # a frame's file name: its number, and whether it is the small copy
SHOWN = re.compile(rf'^/feed/(now\.json|f(?:{SEQ})(?:_s)?\.jpg)$')   # all a basin may fetch: never the key, never state.json
W, H, STEPS, GUID = 640, 480, 10, 1.5                   # frame size; LCM steps of a dream; guidance
OREF_W, OREF_S = 0.7, (0.68, 0.72)                      # a face at the sink as omni reference: how much it steers its dream, and how freely that dream redraws
FACE_TTL, SEG_F = 6, 6                                # a face lasts while frames keep coming (one every 2 s); its walks run in shorter stretches
DREAM_S = (.34, .44)                                   # how hard a dream pulls toward its words: the subject just surfaces, barely clear (uncanny)
WORDS_MIX = (.08, .25)                                 # each dream's words lie between two prompts, the second a trace: a continuum, the first still names it
WP_F, WP_STR, WP_STEPS = (.25, .5, .75), (.40, .46, .40), 8   # waypoints: where on the way; how hard; steps
WP_STR_MJ = (.55, .5, .4)                               # heading to her own Midjourney picture: dream less near it, so it arrives
SEG = 4                                                 # frames from one knot to the next: 16 a dream, 40-46 s, so a 20 s visitor has about an even chance
                                                        # of seeing one subject become the next (was 12: 48 frames, 2 minutes; README, Sleepwalking).
                                                        # verse/sync.html copies 4*SEG as WALK_FRAMES to time its bloom (a face's walks, 4*SEG_F frames,
                                                        # are not timed by it): change both, and code/test_spring.py fails while they differ
QMAX, PREROLL, CAD = 6, 3, (2.5, 3.5)                   # frames held for an even pace; held before the first; seconds a frame
MJ_EXT = ('.png', '.jpg', '.jpeg', '.webp')

CORE = ['flower', 'flower in bloom', 'peony', 'daisy', 'skull', 'soap bubble', 'a face, eyes closed', 'a face in profile']   # hers
NOTES = ['pearls', 'a moth', 'an hourglass', 'a glass bottle', 'smoke from a snuffed candle', 'hands under running water',   # at most one
         'a pocket watch', 'a cracked egg', 'a wilting tulip', 'an oyster shell', 'a butterfly', 'a feather', 'a glass of water',
         'a hand mirror', 'a seashell', 'a peeled lemon', 'falling petals', 'a dragonfly', 'melting ice', 'a bee', 'a lit candle',
         'a broken string of pearls', 'spilled wine', 'a snail', 'a burnt match', 'a key', 'a cut pomegranate', 'a sparrow',
         'a wristwatch', 'a fallen petal', 'a cracked mirror', 'a coin', 'a dried rose', 'a glass marble', 'a silk ribbon', 'a wasp nest']
MOODS = ['dissolving into light', 'blooming', 'about to burst', 'half erased', 'in a long exposure', 'melting slowly',
         'scattering into dust', 'reflected in glass', 'drifting apart', 'holding still', 'breathing in', 'caught in a current',
         'fading at the edges', 'rising like steam', 'under water', 'just before waking', 'unravelling', 'turning to glass',
         'coming into focus', 'in slow motion', 'frozen mid-air', 'cracking open', 'pooling', 'overflowing', 'surfacing',
         'losing its color', 'asleep', 'weightless']
LIGHT = ['', 'in moonlight', 'at first light', 'in a single shaft of light', 'backlit', 'in the dark', 'by candlelight',
         'in cold light', 'in silver light', 'through rain', 'in a mirror', 'at dusk', 'in the last light',
         'lit from below', 'in lamplight', 'in a long shadow', 'through frosted glass', 'by a window']        # often none
STYLE = ('silver gelatin photograph, hard light, crisp point cloud of white dots, a few tiny copper sparks, '
         'vertical glitch streaks, deep black background, high contrast, film grain')
NEG = ('text, watermark, signature, frame, border, grid, colorful, pastel, cartoon, illustration, painting, blurry, soft glow, haze, '
       'fog, blue tint, sepia, washed out, low contrast, deformed hands, extra fingers, gold ball')
STATUE = ('a smooth white marble statue of a face, eyes closed, serene, a fine mesh of depth points across the head, polished stone, '
          'clean edges')                               # a face at the sink, dreamed as a statue: their likeness, made smooth and still
NEG_FACE = ', rough, noisy, blotchy, smeared, broken edges, deformed, ugly'
GLASS = {'soap bubble': 'clear glass soap bubble'}       # her bubbles are clear glass with a few sparks; the model makes gold balls

def prompts(state):
    """Functionally endless prompts: three subjects (hers, at most one other vanitas object), in an order, a mood and sometimes a
    light. The space is walked by a stride that visits every prompt once, in a scrambled order, without storing it; the place in
    it survives a restart. A dream takes two of them (WORDS_MIX); at a dream every 40 to 46 s the 1.3 million come round in
    about ten months."""
    trios = [c for c in itertools.combinations(CORE + NOTES, 3) if sum(x in NOTES for x in c) <= 1
             and any(x in c for x in ('skull', 'soap bubble')) and any(x in c for x in CORE[:4] + ['skull'])]
    orders = list(itertools.permutations(range(3)))
    N = len(trios)*len(orders)*len(MOODS)*len(LIGHT)
    def stride(r):                                      # a step coprime to N: i -> (a*i + b) % N visits every index once
        a = r.randrange(N//3, N) | 1
        while math.gcd(a, N) != 1: a += 2
        return a, r.randrange(N)
    if 'stride' not in state:                           # each life draws its own walk from the machine's entropy, kept so a restart
        state['stride'] = stride(random.Random(state.get('life', 7)) if state.get('i') else random.SystemRandom())   # never repeats a prompt
    if state.get('N', N) != N: state['stride'] = stride(random.SystemRandom())   # the grammar changed: a new walk that fits it
    state['N'] = N
    a, b = state['stride']
    while True:
        if state['i'] and state['i'] % N == 0:
            state['life'] = state.get('life', 7) + 1; state['stride'] = stride(random.SystemRandom()); a, b = state['stride']
        x = (a*(state['i'] % N) + b) % N; state['i'] += 1
        x, li = divmod(x, len(LIGHT)); x, mi = divmod(x, len(MOODS)); ti, oi = divmod(x, len(orders))
        c = [trios[ti][j] for j in orders[oi]]; m = MOODS[mi] + (' ' + LIGHT[li] if LIGHT[li] else '')
        yield f"vanitas [{', '.join(c)}], {m}", f"vanitas, {', '.join(GLASS.get(y, y) for y in c)}, {m}, {STYLE}"

def mj_words(im):
    """The words of a Midjourney image, from its own metadata: the prompt before the first --parameter, or 'vanitas'."""
    text = im.info.get('Description') or ''                     # PNG: a tEXt chunk, 'prompt --params Job ID: <uuid>'
    if not text:
        try: text = im.getexif().get(270) or ''                 # JPEG, WebP: the EXIF image description
        except Exception: text = ''
    if not text:
        x = im.info.get('xmp') or im.info.get('XML:com.adobe.xmp') or ''
        if isinstance(x, bytes): x = x.decode('utf8', 'ignore')
        m = re.search(r'<dc:description>.*?<rdf:li[^>]*>(.*?)</rdf:li>', x, re.S)
        text = html.unescape(m.group(1)) if m else ''
    if isinstance(text, bytes): text = text.decode('utf8', 'ignore')
    w = ' '.join(str(text).split()).split(' Job ID: ')[0].split(' --')[0].strip()
    w = re.sub(r'^(\S*(https?://|s\.mj\.run/)\S*\s*)+', '', w).strip()    # image prompts lead with links; the basin shows words
    return w[:160] if w and not w.startswith('--') else 'vanitas'

def sd_prompt(words):
    """Midjourney's words in the dream's own grammar: vanitas [a, b] becomes vanitas, a, b, and the style."""
    w = re.sub(r'(\s*[,\[\]]\s*)+', ', ', words).strip(' ,') or 'vanitas'
    for a, b in GLASS.items(): w = w.replace(a, b)
    return w + ', ' + STYLE

class Inbox:
    """Kat's hand-made Midjourney images. Read only: never moved, renamed or deleted. Each picture is taken once, the oldest
    first, whatever its file is called; state.json remembers it (path: size, mtime, sha1), so a restart does not take it again."""
    def __init__(self, path, state, lock):
        self.path, self.state, self.lock, self.bad = path, state, lock, {}
        self.hashes = {u[2] for u in state.get('mj_used', {}).values() if len(u) > 2}
    def used(self, rp):
        return self.state.get('mj_used', {}).get(rp)
    def mark(self, rp, rec):
        with self.lock: self.state.setdefault('mj_used', {})[rp] = rec; self.hashes.add(rec[2])
    def next(self):
        from PIL import Image
        try: names = os.listdir(self.path)
        except OSError: return None
        now, waiting = time.time(), []
        for n in names:
            p = os.path.join(self.path, n)
            if n.startswith('.') or not n.lower().endswith(MJ_EXT): continue
            try: st = os.stat(p)
            except OSError: continue
            sig = [st.st_size, st.st_mtime_ns]
            if now - st.st_mtime < 2 or self.bad.get(p) == sig: continue     # still arriving, or unreadable as it stands
            u = self.used(os.path.realpath(p))
            if u and u[:2] == sig: continue
            waiting.append((st.st_mtime, n, p, sig))
        for _, n, p, sig in sorted(waiting):
            rp = os.path.realpath(p)
            try:
                data = open(p, 'rb').read(); h = hashlib.sha1(data).hexdigest()
                if h in self.hashes: self.mark(rp, sig + [h]); continue         # a picture already taken, under any name
                im = Image.open(io.BytesIO(data)); im.load(); words = mj_words(im); im = im.convert('RGB')
            except Exception: self.bad[p] = sig; continue
            self.mark(rp, sig + [h])
            return n, im, words, h
        return None

# ---- the feed: frames, and one small file that says what is newest
class Feed:
    def __init__(self, keep=60):
        os.makedirs(FEED, exist_ok=True); self.keep, self.seq, self.last, self.every, self.up = keep, 0, None, 2.0, None
        self.last_now = None                            # what now.json last said
        self.lock = threading.Lock()                    # the dreaming thread changes the state while the pouring thread saves it
        try: self.state = json.load(open(os.path.join(FEED, 'state.json')))
        except Exception: self.state = {'i': 0, 'life': 7}
        on_disk = [int(m.group(1)) for m in map(FRAME.fullmatch, os.listdir(FEED)) if m and not m.group(2)]
        self.seq = max([self.state.get('seq', 0)] + on_disk)   # never reuse a frame name: browsers keep frames as immutable
    def sweep(self):
        """Frames an unclean stop left behind go: publish() only ever removes the one frame that has just become the 61st, so a
        frame whose turn was missed would stay for good. Called where the water is poured, so a --sheet run removes nothing."""
        for f in os.listdir(FEED):
            m = FRAME.fullmatch(f)
            if not m or int(m.group(1)) > self.seq - self.keep: continue
            try: os.remove(os.path.join(FEED, f))
            except OSError as e: say(f'feed: {f} could not be removed ({e.__class__.__name__}); left where it is')   # never a reason not to start
    def put(self, img, words): self.publish(self.prepare(img, words))
    def prepare(self, img, words):                  # the files first: the 4K frame and its small copy
        self.seq += 1; big, small = f'f{self.seq:06d}.jpg', f'f{self.seq:06d}_s.jpg'
        self.up.write(img, os.path.join(FEED, big), os.path.join(FEED, small))
        return self.seq, big, small, words
    def publish(self, rec):                         # then the one small file that says what is newest
        seq, big, small, words = rec; now = time.time()
        if self.last: self.every = 0.8*self.every + 0.2*(now - self.last)
        self.last = now
        self.last_now = {'t': now, 'seq': seq, 'frame': big, 'small': small, 'prompt': words, 'every': round(self.every, 2), 'face': time.time() - FACE_SEEN['at'] < FACE_TTL + 20}   # someone at the sink, by the newest frame that held a face
        self.write('now.json', dict(self.last_now, tap=True))
        with self.lock: self.state['seq'] = seq; s = json.dumps(self.state)
        self.write('state.json', s)
        for old in (f'f{seq - self.keep:06d}.jpg', f'f{seq - self.keep:06d}_s.jpg'):
            if os.path.exists(os.path.join(FEED, old)): os.remove(os.path.join(FEED, old))
    def rest(self):                                 # the tap closed: say so at once, then make nothing until it opens
        if self.last_now: self.write('now.json', dict(self.last_now, tap=False, t=time.time()))
        while not TAP['on']: time.sleep(0.25)
        self.last = None
    def write(self, name, obj):
        tmp = os.path.join(FEED, '.' + name)
        with open(tmp, 'w') as f: f.write(obj if isinstance(obj, str) else json.dumps(obj))
        os.replace(tmp, os.path.join(FEED, name))

FACES = []                                          # at most one face waiting, in memory only
FACE_SEEN = {'at': 0., 'sent': 0.}                  # when a frame from the sink's camera last held a face, and when one last came
TAP = {'on': True}                                  # the sink's lever: down, generation stops, no data flows, and every basin drains
def wait_tap():
    while not TAP['on']: time.sleep(0.25)

def face_key():
    os.makedirs(FEED, exist_ok=True); f = os.path.join(FEED, 'key')
    if not os.path.exists(f): open(f, 'w').write(secrets.token_urlsafe(18))
    return open(f).read().strip()

def serve(port, lan):
    key = face_key()
    class H(http.server.SimpleHTTPRequestHandler):
        def do_POST(self):                          # the sink's camera: one frame, with the key
            n = int(self.headers.get('Content-Length') or 0)
            path = self.path.split('?')[0]
            if path not in ('/feed/face', '/feed/tap') or not secrets.compare_digest(self.headers.get('X-Face-Key', ''), key) or not 0 < n < 3_000_000:
                self.send_response(403); self.end_headers(); return
            data = self.rfile.read(n)
            if path == '/feed/face': FACES[:] = [data]; FACE_SEEN['sent'] = time.time()
            else: TAP['on'] = data.strip() != b'off'
            self.send_response(204); self.end_headers()
        def do_OPTIONS(self):
            self.send_response(204); self.send_header('Access-Control-Allow-Methods', 'POST'); self.send_header('Access-Control-Allow-Headers', 'X-Face-Key'); self.end_headers()
        def translate_path(self, path):
            p = path.split('?')[0]
            if p in ('/', '/index.html', '/sync.html'): return PAGE
            m = SHOWN.match(p)
            return os.path.join(FEED, m.group(1)) if m else os.path.join(FEED, '__none__')
        def do_GET(self):
            if self.path == '/': self.send_response(302); self.send_header('Location', '/sync.html?spring'); self.end_headers(); return
            super().do_GET()
        def end_headers(self):
            self.send_header('Access-Control-Allow-Origin', '*'); self.send_header('Access-Control-Allow-Private-Network', 'true')
            p = self.path.split('?')[0]
            if p.endswith('.json'): self.send_header('Cache-Control', 'no-store')
            elif p.endswith('.jpg'): self.send_header('Cache-Control', 'public, max-age=86400, immutable')   # a frame never changes
            super().end_headers()
        def log_message(self, *a): pass
    srv = http.server.ThreadingHTTPServer(('0.0.0.0' if lan else '127.0.0.1', port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    say(f'veritas: http://127.0.0.1:{port}/')

def tool(name):
    """A command-line tool, found even when launchd starts the spring with a bare PATH."""
    import shutil
    for d in ('', '/opt/homebrew/bin', '/usr/local/bin', os.path.expanduser('~/.local/bin'), os.path.expanduser('~/bin')):
        exe = shutil.which(name, path=d or None)
        if exe: return exe

def log_to(path, cap=4 << 20, every=60):
    """--log FILE: all the spring says, and the tools it starts, goes to FILE, which stays under about cap bytes: past it the
    file is copied to FILE.1 and emptied (a line written in that instant can be lost). For a spring started by launchd, which
    keeps a log open for good and never trims it."""
    import shutil
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)   # appended: emptying the file leaves no hole before the next line
    os.dup2(fd, 1); os.dup2(fd, 2)
    def trim():
        while True:                                         # looked at before the first wait: a spring that keeps dying young is capped too
            if os.fstat(fd).st_size > cap:
                try: shutil.copyfile(path, path + '.1')
                except OSError as e: say(f'log: the part before could not be kept ({e})')   # a full disk: emptying is what helps
                os.ftruncate(fd, 0)
            time.sleep(every)
    threading.Thread(target=trim, daemon=True).start()

# ---- the public tunnel. One keeper thread starts cloudflared, asks it whether Cloudflare still holds the tunnel, and when it
# does not, starts cloudflared again alone: the model stays loaded and the dream goes on. Every step is one dated line.
# A connection is not yet a reachable address: public DNS carries a new tunnel's name some minutes later (Name).
TUNNEL_LOOK = (2, 15)       # seconds between looks at cloudflared's own /ready: while it has no connection; while it has one
TUNNEL_DOWN = 60            # seconds without a connection before cloudflared is started again; it mends shorter drops itself
TUNNEL_AGAIN = (5, 300)     # seconds before the next cloudflared: doubled each time a tunnel dies young, so never a tight loop
TUNNEL_HELD = 600           # a tunnel that had a connection this long did not die young: the wait goes back to the first
TUNNEL_NAMED = (3600, 14400)  # seconds a connected tunnel may wait for public DNS to carry its name before a new one is started. Measured
                            # 28 Dec 2026: 208 s, under 300 s, and 1033 s (that one with a second quick tunnel open from the same Mac), so the
                            # first patience is about three of the longest; doubled each time a name is given up, back to the first once one appears
NAME_LOOK = 30              # seconds between asks of public DNS while the name is not there yet
POINT_AGAIN = (15, 900)     # seconds before the pointer is tried again: doubled after each failure (GitHub down, the network away)

def tunnel(port):
    """A Cloudflare quick tunnel from this Mac: veritas, public, for as long as the spring runs. Frames are not cached at the
    edge on a quick tunnel, so every viewer drinks from this Mac's upload."""
    import atexit, signal
    exe = tool('cloudflared')
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))   # a plain kill still closes the tunnel on the way out
    if not exe: say('public: cloudflared not found, so veritas stays on this Mac'); return
    now = []                                                # the cloudflared running now
    atexit.register(lambda: [pr.terminate() for pr in now])
    threading.Thread(target=keep_tunnel, args=(exe, port, now), daemon=True).start()

def keep_tunnel(exe, port, now):
    """For as long as the spring runs: one cloudflared after another (one_tunnel), with a wait between them that doubles while
    tunnels die young and goes back to the first after one that held."""
    pointer, name, wait = Pointer(), Name(), TUNNEL_AGAIN[0]
    try:
        while True:
            up = one_tunnel(exe, port, now, pointer, name)
            wait = TUNNEL_AGAIN[0] if up >= TUNNEL_HELD else min(2*wait, TUNNEL_AGAIN[1])
            say(f'public: the next cloudflared starts in {wait:g} s'); time.sleep(wait)
    except Exception:                                       # a keeper that died would leave the spring dreaming to nobody: stop whole,
        import traceback                                    # as the spring did before it had a keeper, and be started again
        try:
            traceback.print_exc(); say('public: the tunnel keeper failed; stopping so the spring starts again whole')
            for pr in now: pr.terminate()
        finally: os._exit(1)

def one_tunnel(exe, port, now, pointer, name):
    """Start cloudflared with a metrics port of its own, stay with it while its tunnel lives, then stop it, however the stay
    ended: none is ever left running beside the next. Returns the seconds its tunnel had a connection, 0 if it could not start
    or its name never reached public DNS."""
    import socket, subprocess
    try:
        with socket.socket() as s: s.bind(('127.0.0.1', 0)); metrics = s.getsockname()[1]   # free now: /ready there is this cloudflared's, not another's
        pr = subprocess.Popen([exe, 'tunnel', '--no-autoupdate', '--metrics', f'127.0.0.1:{metrics}', '--url', f'http://127.0.0.1:{port}'],
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    except OSError as e: say(f'public: cloudflared could not be started ({e})'); return 0.
    now[:] = [pr]; seen, news = [], threading.Event()
    say(f'public: cloudflared started (pid {pr.pid}; it answers on http://127.0.0.1:{metrics}/ready)')
    reader = threading.Thread(target=read_address, args=(pr, seen, news), daemon=True); reader.start()
    try: return watch_tunnel(pr, metrics, seen, news, pointer, name)
    finally:
        pr.terminate()
        try: pr.wait(10)
        except subprocess.TimeoutExpired: pr.kill(); pr.wait()
        reader.join(5)

def read_address(pr, seen, news):
    """cloudflared's own lines: each new public address goes into seen. It repeats its address on every reconnect; a quick
    tunnel's name is words joined by hyphens, which keeps api.trycloudflare.com in an error line from being taken for one."""
    for line in pr.stderr:
        m = re.search(r'https://[a-z0-9]+(-[a-z0-9]+)+\.trycloudflare\.com', line)
        if m and m.group(0) not in seen[-1:]: seen.append(m.group(0)); say(f'veritas, public: {m.group(0)}/'); news.set()
    news.set()                                              # its lines ended: it has exited, and the keeper need not wait for its next look

def ready(metrics):
    """How many connections to Cloudflare cloudflared says it holds (its own /ready, which answers 503 with the count in the
    body when there are none); 0 when it does not answer at all."""
    import http.client
    c = http.client.HTTPConnection('127.0.0.1', metrics, timeout=5)
    try: c.request('GET', '/ready'); return int(json.loads(c.getresponse().read())['readyConnections'])
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError): return 0
    finally: c.close()

class Link:
    """Whether one cloudflared has a connection to Cloudflare, by its own /ready: since when it has none, and the seconds it has
    had one. On the clock that only goes forward, as the pointer's waits are: a corrected wall clock changes neither."""
    def __init__(self): self.up, self.since, self.down = 0., None, time.monotonic()
    def look(self, n, address):                             # n connections ready now: say so when that changed
        if n and self.down is not None:
            self.down, self.since = None, time.monotonic(); say(f'public: the tunnel is up ({n} ready): {address}')
        elif not n and self.down is None:
            self.down = time.monotonic(); self.up += self.down - self.since; say('public: the tunnel has no connection to Cloudflare')
    def lost(self): return self.down is not None and time.monotonic() - self.down >= TUNNEL_DOWN
    def held(self): return self.up + (time.monotonic() - self.since if self.down is None else 0.)

def watch_tunnel(pr, metrics, seen, news, pointer, name):
    """Stay with one cloudflared until it exits, has had no connection to Cloudflare for TUNNEL_DOWN seconds (a quick tunnel
    Cloudflare has dropped never comes back, cloudflared only retries for ever), or public DNS still lacks its name after the
    name's patience. While it has a connection the pointer is kept on its address: at once, not when the name appears, since
    the site takes 40 to 90 s to publish a pointer and that runs inside the wait for the name. Returns the seconds it had a
    connection, 0 when its name never appeared."""
    link, gone = Link(), False
    while pr.poll() is None and not link.lost() and not gone:
        news.wait(TUNNEL_LOOK[link.down is None]); news.clear()   # woken early by a new address, or by cloudflared's exit
        n = ready(metrics); link.look(n, (seen or ['cloudflared printed no address'])[-1])
        if n and seen: pointer.aim(seen[-1] + '/feed/'); pointer.tick(); gone = name.look(seen[-1])
    say('public: ' + (f'cloudflared exited ({pr.returncode})' if pr.poll() is not None else
                      f'{name.host} is still not in public DNS; stopping cloudflared (pid {pr.pid}) for a new name, the spring dreams on' if gone else
                      f'no connection for {TUNNEL_DOWN} s; stopping cloudflared (pid {pr.pid}), the spring dreams on'))
    return 0. if gone else link.held()

def named(host):
    """Whether public DNS carries this name, asked of 1.1.1.1 over HTTPS so that neither this Mac's resolver nor its cache
    answers: True when it has an address; False when the answer is that there is no such name; None when it could not be
    asked, was refused, or said neither."""
    import http.client
    c = None
    try:
        c = http.client.HTTPSConnection('1.1.1.1', timeout=5)
        c.request('GET', f'/dns-query?name={host}&type=A', headers={'accept': 'application/dns-json'})
        r = c.getresponse(); a = json.loads(r.read())
        if r.status != 200 or a.get('Status') not in (0, 3): return None
        if a['Status'] == 3: return False
        return True if any(x.get('type') == 1 and x.get('data') for x in a.get('Answer') or []) else None
    except (OSError, http.client.HTTPException, ValueError, AttributeError, TypeError): return None
    finally:
        if c: c.close()

class Name:
    """Whether visitors can find the tunnel. cloudflared has its connection minutes before public DNS carries the new name, and
    until then the address reaches nobody while /ready says all is well. look(address) has the name asked for every NAME_LOOK
    seconds until it is there, each ask on a thread of its own so that a slow answer never holds up the keeper's look at the
    tunnel, and says when it is there; it returns True once the name has been missing for the patience, and the next name is
    given twice as long, back to the first once one appears. An answer that could not be had counts for nothing, and is said
    once, so a check that cannot ask is not taken for one that found all well. One Name for all the tunnels, as the patience
    outlives each."""
    def __init__(self): self.host, self.patience, self.asking, self.heard = None, TUNNEL_NAMED[0], None, []
    def look(self, address):                                # from the keeper's thread, while the tunnel has a connection
        host, t = address.split('//')[-1], time.monotonic()
        if host != self.host: self.host, self.there, self.first, self.due, self.missing, self.deaf = host, False, t, 0., None, False
        heard = [self.heard.pop(0) for _ in range(len(self.heard))]
        gone = any([self.hear(there, when) for h, there, when in heard if h == host])   # an answer about an earlier name is dropped
        if not (self.there or gone or t < self.due or (self.asking and self.asking.is_alive())):   # one ask at a time
            self.due = t + NAME_LOOK; self.asking = threading.Thread(target=lambda: self.heard.append((host, named(host), t)), daemon=True); self.asking.start()
        return gone
    def hear(self, there, t):                               # one answer about this name, asked at t (it may be read much later, after a
                                                            # gap in the connection): True when it was missing for the patience
        if there:
            self.there, self.patience = True, TUNNEL_NAMED[0]
            say(f'public: {self.host} is in public DNS {t - self.first:.0f} s after its connection: visitors can reach it')
        elif there is None:
            if not self.deaf: self.deaf = True; say(f'public: public DNS could not be asked about {self.host}; nothing is done on that, and it is asked again')
        elif self.missing is None:
            self.missing = t; say(f'public: {self.host} is not in public DNS yet, so it reaches nobody; it is given {self.patience:g} s')
        elif t - self.missing >= self.patience:
            self.patience = min(2*self.patience, TUNNEL_NAMED[1]); return True
        return False

class Pointer:
    """Where the public basin is told to look, written until it lands: aim(feed) names the address; tick() starts a try when
    one is due, on a thread of its own, so a slow GitHub never holds up the keeper's look at the tunnel; after each failure
    the wait is twice as long."""
    def __init__(self): self.want = self.have = self.trying = None; self.due, self.wait, self.lock = 0., POINT_AGAIN[0], threading.Lock()
    def aim(self, feed):
        with self.lock:
            if feed != self.want: self.want, self.due, self.wait = feed, 0., POINT_AGAIN[0]
    def tick(self):                                         # from the keeper's thread only; one try at a time, so two addresses land in order
        if self.want == self.have or time.monotonic() < self.due or (self.trying and self.trying.is_alive()): return
        self.trying = threading.Thread(target=self.write, args=(self.want,), daemon=True); self.trying.start()
    def write(self, feed):
        ok = point(feed)
        with self.lock:
            if ok: self.have = feed
            elif feed == self.want:                         # a newer address keeps the first wait it was given
                say(f'public basin: the pointer is tried again in {self.wait:g} s'); self.due = time.monotonic() + self.wait; self.wait = min(2*self.wait, POINT_AGAIN[1])

def point(feed):
    """Tell the public basin where the spring is now: verse/spring.json on the site, written through the GitHub API, so the plain
    veritas address finds the water after every restart. On the sink's Mac mini the key is spring_feed/github_token, a fine-grained
    token that may only write this repository's contents; without it, a gh login; without either, the address stays in the log.
    True when there is nothing left to write; False when the write failed and is worth another try (Pointer)."""
    import base64, subprocess, urllib.request
    if os.environ.get('SPRING_POINTER') == '0': return True
    api, body = 'repos/kat-titter/vanitas-veritas/contents/verse/spring.json', json.dumps({'feed': feed}) + '\n'
    tok_file = os.path.join(FEED, 'github_token')
    try: tok = open(tok_file).read().strip() if os.path.exists(tok_file) else ''
    except (OSError, ValueError) as e: say(f'public basin: the token could not be read ({e})'); return False   # not there to open, or not text
    gh = None if tok else tool('gh')
    if not tok and not gh: return True
    def call(method, data=None):
        if tok:
            rq = urllib.request.Request('https://api.github.com/' + api, method=method, data=data and json.dumps(data).encode(),
                                        headers={'Authorization': 'Bearer ' + tok, 'Accept': 'application/vnd.github+json'})
            try:
                with urllib.request.urlopen(rq, timeout=30) as r: return json.load(r)
            except urllib.error.HTTPError as e:
                if e.code == 404 and method == 'GET': return {}
                raise RuntimeError(f'GitHub {e.code}')
        args = [gh, 'api', '-X', method, api] + [x for k, v in (data or {}).items() for x in ('-f', f'{k}={v}')]
        r = subprocess.run(args, capture_output=True, text=True, timeout=30)
        if r.returncode and method != 'GET': raise RuntimeError(r.stderr.strip()[:120])
        return json.loads(r.stdout or '{}') if r.returncode == 0 else {}
    try:
        cur = call('GET')
        if base64.b64decode(cur.get('content', '')).decode(errors='ignore') == body: say('public basin already points here'); return True
        put = {'message': 'spring: where the water is now', 'content': base64.b64encode(body.encode()).decode()}
        if cur.get('sha'): put['sha'] = cur['sha']
        call('PUT', put); say('public basin points here'); return True
    except Exception as e: say(f'public basin: could not point here ({e})'); return False

# ---- the spring's run: three small helpers, then the steps of main() in the order they run; main() at the bottom is the recipe
def fill(im):                                   # crop to 4:3, never stretch
    from PIL import Image
    im = im.convert('RGB'); w, h = im.size; s = max(W/w, H/h); im = im.resize((round(w*s), round(h*s)), Image.LANCZOS)
    l, t = (im.width - W)//2, (im.height - H)//2; return im.crop((l, t, l + W, t + H))

def look(im):                                   # mean light, and how much of the picture is warm (R - B > 40)
    import numpy as np
    x = np.asarray(im.convert('RGB'), np.float32)
    return float((0.299*x[..., 0] + 0.587*x[..., 1] + 0.114*x[..., 2]).mean()), float(((x[..., 0] - x[..., 2]) > 40).mean())

def new_seed(): return secrets.randbits(62)    # a noise of its own for every dream, drawn fresh (one shared noise imprints one picture on all)

def parse_args():
    ap = argparse.ArgumentParser(); ap.add_argument('--sheet', type=int, default=0)
    ap.add_argument('--out', default=''); ap.add_argument('--inbox', default='')
    ap.add_argument('--log', default='')
    ap.add_argument('--dry', action='store_true'); ap.add_argument('--lan', action='store_true'); ap.add_argument('--port', type=int, default=8770)
    ap.add_argument('--public', action='store_true'); ap.add_argument('--faces', action='store_true')
    return ap.parse_args()

def serve_basin(a):
    """veritas, the web basin, from this Mac (and through a tunnel with --public); with --dry that is all, forever: the water off."""
    if not a.sheet: serve(a.port, a.lan)
    if a.public and not a.sheet: tunnel(a.port)
    if a.dry:
        say('no GPU: the water is off')
        while True: time.sleep(3600)

def face_adapter(pipe, faces):
    """With --faces, a face at the sink steers its dream the way Midjourney's --oref does (IP-Adapter, face model): True once it
    is loaded. Without it the adapter is not loaded: a dream with no face came out the same to the last bit either way, and the
    GPU held 3.1 GB instead of 6.9 (16 recorded calls, 2026-12-31). A face that arrives anyway is blended in."""
    if not faces: return False
    try: pipe.load_ip_adapter('h94/IP-Adapter', subfolder='models', weight_name='ip-adapter-plus-face_sd15.safetensors'); return True
    except Exception as e: say(f'omni reference off ({str(e)[:80]}); a face is blended in instead'); return False

def wake(faces=False):
    """The dreaming model on the GPU (SD 1.5 + LCM-LoRA; IP-Adapter for a face, with faces, if it loads) and its ways in and out: dec and enc
    (latent to picture and back), ip_of (a face as a reference), embed (words), the fixed words E0, EF, NEF, and dream_lat (one dream)."""
    os.environ.setdefault('HF_HUB_OFFLINE', '1')
    import torch
    from PIL import Image
    from diffusers import StableDiffusionImg2ImgPipeline, LCMScheduler
    from latent import Vae, decoder_engine          # the VAE's way in and out
    dev = 'mps' if torch.backends.mps.is_available() else 'cuda' if torch.cuda.is_available() else 'cpu'
    pipe = StableDiffusionImg2ImgPipeline.from_pretrained('stable-diffusion-v1-5/stable-diffusion-v1-5', torch_dtype=torch.float32,
                                                          safety_checker=None, requires_safety_checker=False)
    pipe.scheduler = LCMScheduler.from_config(pipe.scheduler.config)
    pipe.load_lora_weights('latent-consistency/lcm-lora-sdv1-5', weight_name='pytorch_lora_weights.safetensors'); pipe.fuse_lora(); pipe.unload_lora_weights()
    OREF = face_adapter(pipe, faces)
    engine = None
    if dev == 'mps':                                # the way out through Core ML in a process of its own, converted from the VAE while it is still on the CPU
        try: engine = decoder_engine(pipe.vae, H//8, W//8)
        except Exception as e: say(f'decode: no Core ML decoder ({type(e).__name__}: {str(e)[:80]}); the GPU decodes')
    if dev != 'cpu': pipe.unet.to(torch.float16); pipe.text_encoder.to(torch.float16)   # half the time for a dream; the VAE's way in stays fp32
    if OREF and dev != 'cpu': pipe.image_encoder.to(torch.float16)
    pipe = pipe.to(dev)
    pipe.set_progress_bar_config(disable=True)     # no attention slicing: in fp16 on the Mac's GPU it turns a dream to NaN
    V = Vae(pipe.vae, dev, fast=dev != 'cpu', say=say, engine=engine); dec = V.dec   # the way out: Core ML on the GPU, else fp16 (0.7 of fp32's time), else fp32 for a frame that
                                                                      # is not finite (an older note: fp16 decodes went black; 0 of 96 did, 2026-12-31)
    def ip_of(im):                                  # a face's reference, as the dream's attention sees it; computed once per face
        return pipe.prepare_ip_adapter_image_embeds(im, None, dev, 1, GUID > 1)
    NOIP = ip_of(Image.new('RGB', (224, 224), (128, 128, 128))) if OREF else None   # no face: the adapter is there, weighted 0
    def enc(im): return V.enc(fill(im))
    @torch.no_grad()
    def embed(prompt): return pipe.encode_prompt(prompt, dev, 1, True, NEG)
    E0, NE = embed(sd_prompt('vanitas'))            # the negative is the same for every dream
    EF, NEF = pipe.encode_prompt(STATUE + ', ' + STYLE, dev, 1, True, NEG + NEG_FACE)   # and a face's own words, kept clean
    def dream_lat(init, E, s, steps, seed, ip=None, w=0., ne=None):   # img2img in latent space: no encode on the way in, no decode on the way out
        g = torch.Generator(device=dev).manual_seed(seed)
        more = {}
        if OREF: pipe.set_ip_adapter_scale(w if ip is not None else 0.); more = {'ip_adapter_image_embeds': ip if ip is not None else NOIP}
        z = pipe(prompt_embeds=E, negative_prompt_embeds=NE if ne is None else ne, image=init, strength=s, num_inference_steps=steps,
                 guidance_scale=GUID, generator=g, output_type='latent', **more).images.float()
        if dev == 'mps': torch.mps.empty_cache()
        if not torch.isfinite(z).all(): raise RuntimeError('a dream came out empty')   # never pour black water
        return z
    return dev, OREF, dec, enc, ip_of, embed, E0, EF, NEF, dream_lat

def learn_taste(enc):
    """Her images as latents (taste), each one's place by its picture's hash (taste_h), and their light and warmth (looks), from
    the first of TASTE that has any; add_taste(im, h) adds one more. With none, the spring stops here."""
    from PIL import Image
    taste, taste_h, looks = [], {}, []              # her images as latents, ungraded; the grade comes once, when a frame is shown
    def add_taste(im, h):
        im = fill(im); taste_h[h] = len(taste); taste.append(enc(im)); looks.append(look(im)); return taste_h[h]
    for f in next((fs for fs in (sorted(glob.glob(g)) for g in TASTE) if fs), []):
        data = open(f, 'rb').read(); add_taste(Image.open(io.BytesIO(data)), hashlib.sha1(data).hexdigest())
    say(f'taste: {len(taste)} of her images')
    if not taste: sys.exit('no taste: put her pictures in source/moodboard (or source/veritas) first')
    return taste, taste_h, looks, add_taste

def recall_midjourney(feed, taste_h, add_taste):
    """Her Midjourney pictures from earlier runs (the last 32 that state.json remembers) back into the taste, if their files are unchanged."""
    from PIL import Image
    for rp, u in list(feed.state.get('mj_used', {}).items())[-32:]:
        try:
            st = os.stat(rp)
            if u[2] not in taste_h and [st.st_size, st.st_mtime_ns] == u[:2]: add_taste(Image.open(rp), u[2])
        except Exception: pass

def watch_faces(enc, ip_of, OREF):
    """The sink's camera: take_face() is the face in front of the sink now, encoded (a latent, and a reference for the IP-Adapter),
    or None. In memory only."""
    import numpy as np
    from PIL import Image
    import cv2
    finder = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    def face_of(data):                              # the largest face, with room round it, as a 4:3 picture; the middle if none is found
        im = Image.open(io.BytesIO(data)).convert('RGB'); a = np.asarray(im)
        f = finder.detectMultiScale(cv2.cvtColor(a, cv2.COLOR_RGB2GRAY), 1.1, 5, minSize=(60, 60))
        if len(f):
            x, y, w, h = max(f, key=lambda b: b[2]*b[3]); cx, cy, hh = x + w/2, y + h*0.55, h*2.1
            W0, H0 = im.size; bw = min(hh*4/3, W0, H0*4/3); bh = bw*3/4   # 4:3, inside the picture: past its edge would be black
            l, t = min(max(cx - bw/2, 0), W0 - bw), min(max(cy - bh/2, 0), H0 - bh)
            im = im.crop((int(l), int(t), int(l + bw), int(t + bh)))
        else: return None                           # nobody in front of the sink
        return fill(im).convert('L').convert('RGB')  # silver: skin would turn the whole frame gold
    pending, enc_at = [], [0.]                      # the face in front of the sink, encoded, in memory only; when it was last encoded
    def take_face():                                # the newest frame from the sink's camera: is someone there? The face lasts while they stay
        if FACES and time.time() - FACE_SEEN['sent'] < FACE_TTL:   # a frame left over from someone already gone is not looked at
            data = FACES.pop()
            try:
                f = face_of(data)
                if f is None: pending.clear()            # the camera looked and nobody was there
                else:
                    if not pending: say('a face at the sink: the water dreams them while they stay')
                    if not pending or time.time() - enc_at[0] > 10:   # the same person: their likeness is refreshed every 10 s, not every frame
                        pending[:] = [(enc(f), ip_of(f) if OREF else None)]; enc_at[0] = time.time()
                    FACE_SEEN['at'] = FACE_SEEN['sent']
            except Exception as e: say(f'a face at the sink could not be used ({e})')
        if pending and time.time() - FACE_SEEN['sent'] >= FACE_TTL: pending.clear()   # the camera stopped looking: they have gone
        return pending[0] if pending else None
    return take_face

def light_watch(looks):
    """watch(im) measures a dream's light and warmth against the range of hers; drift[0] counts the dreams in a row that left it."""
    drift = [0]                                     # dreams in a row whose light or warmth left the range of her images
    def watch(im):                                  # too dark, too bright, too gold or no copper at all: pull harder toward hers
        l, w = look(im)
        far = not (min(x[0] for x in looks) - 8 <= l <= max(x[0] for x in looks) + 8 and min(x[1] for x in looks) <= w <= max(x[1] for x in looks))
        drift[0] = drift[0] + 1 if far else 0; return l, w
    return drift, watch

def walk(feed, words_of, rng, taste, taste_h, add_taste, drift, take_face, embed, EF, NEF, dream_lat, OREF):
    """The walk's three moves: keyframe (where it heads next), detour (how the way there bends) and waypoint (a place on the way,
    dreamed). The words come from words_of, the picks from rng; a face from take_face turns a dream toward the one at the sink."""
    import torch
    from latent import slerp                         # the curves of the walk
    def keyframe(K, inbox=None):
        """Where the walk heads next: the face at the sink if one is waiting, else her newest Midjourney image, else a new dream."""
        ref = take_face()
        if ref is None and inbox is not None:
            got = inbox.next()
            if got:
                name, im, words, h = got
                pull = taste_h[h] if h in taste_h else add_taste(im, h)
                say(f'midjourney: {name}: {words}')
                p = sd_prompt(words)
                return Knot(z=taste[pull], words=words, E=embed(p)[0], pull=pull, seed=new_seed(), key=True, mj=True, prompt=p)
        with feed.lock: words, prompt = next(words_of); words2, prompt2 = next(words_of)
        mix = rng.uniform(*WORDS_MIX)                # between two prompts, at a weight of its own: the words never repeat
        pull, s = None, rng.uniform(*DREAM_S)
        ip = None
        if ref is not None:                         # someone at the sink: their face is the reference for this dream, once
            words += ' --oref you'
            if OREF:                                # the face steers a dream of its own, grown from the last one toward one of hers: a vanitas of them, not their photo
                ip, pull = ref[1], rng.randrange(len(taste)); init = slerp(rng.uniform(0.35, 0.6), K.z, taste[pull]); s = rng.uniform(*OREF_S)
            else:
                if 'a face' not in prompt: prompt = prompt.replace('vanitas, ', 'vanitas, a face, eyes closed, ', 1)
                init = slerp(rng.uniform(0.5, 0.65), K.z, ref[0]); s = rng.uniform(0.52, 0.62)
        else:                                       # the last dream, pulled back toward one of hers; harder if the light has drifted
            pull = rng.randrange(len(taste))
            init = slerp(rng.uniform(0.5, 0.7) if drift[0] >= 3 else rng.uniform(0.35, 0.6), K.z, taste[pull])   # one of hers: a blend of two blurs
        E = torch.lerp(embed(prompt)[0], embed(prompt2)[0], mix)
        words = f"{words} ~ {words2.replace('vanitas ', '', 1)}"
        if ip is not None: E, words = EF, 'vanitas [your face, in marble, eyes closed] --oref you'   # the words say what the water dreams
        sd = new_seed(); return Knot(z=dream_lat(init, E, s, STEPS, sd, ip, OREF_W, NEF if ip is not None else None), words=words, E=E, pull=pull, seed=sd, key=True, mj=False, prompt=prompt, ip=ip)
    def detour(A, B, target=None):
        """The bend of the way from A to B: their middle, pulled toward a third of her images (or the face at the sink)."""
        j = None
        if target is None:
            j = rng.choice([i for i in range(len(taste)) if i not in (A.pull, B.pull)] or list(range(len(taste)))); target = taste[j]
        t = rng.uniform(0.2, 0.4); return slerp(t, slerp(0.5, A.z, B.z), target), t, j
    def waypoint(A, B, det, n):
        """A place on the way, dreamed: from the bent curve at WP_F[n], with the words halfway between and the noise of the dream ahead."""
        f = WP_F[n]; init = slerp(f, slerp(f, A.z, det), slerp(f, det, B.z))
        ia, ib = getattr(A, 'ip', None), getattr(B, 'ip', None)    # a face fades in on the way to its dream, and out on the way from it
        ip, w = (ib, OREF_W) if ib is not None else (ia, OREF_W*(1 - f)) if ia is not None else (None, 0.)   # toward a face: at once; away: fading
        z = dream_lat(init, torch.lerp(A.E, B.E, f), (WP_STR_MJ if B.mj else WP_STR)[n], WP_STEPS, B.seed, ip, w, NEF if ip is not None else None)
        return Knot(z=z, words=B.words, key=False, mj=False)
    return keyframe, detour, waypoint

def contact_sheet(a, K0, keyframe, detour, waypoint, dec, looks):
    """--sheet N: N dreams on one contact sheet, and one walk strip from the first still to the first dream, each step timed."""
    from PIL import Image
    from harmonize import harmonize                 # the palette lock the sources were graded with
    from latent import catmull
    def along(win, s):                              # the point s knots past win[1] on the path through win
        m = min(int(s), len(win) - 4); return catmull(s - m, *win[m:m + 4])
    out = a.out or FEED; os.makedirs(out, exist_ok=True); keys, tt = [K0], []
    for j in range(a.sheet):
        t0 = time.time(); keys.append(keyframe(keys[-1])); tt.append(time.time() - t0); l, w = look(dec(keys[-1].z))
        say(f'{tt[-1]:.1f}s  {keys[-1].words}   (light {l:.0f}, warm {w:.3f})')
    say(f'hers: light {min(x[0] for x in looks):.0f} to {max(x[0] for x in looks):.0f}, warm {min(x[1] for x in looks):.3f} to '
          f'{max(x[1] for x in looks):.3f}, mean {sum(x[1] for x in looks)/len(looks):.3f}')
    A, B = keys[0], keys[1]; det, tw, ws, dt, strip = detour(A, B)[0], [], [], [], []
    for n in range(3): t0 = time.time(); ws.append(waypoint(A, B, det, n).z); tw.append(time.time() - t0)
    after = waypoint(B, keys[2], detour(B, keys[2])[0], 0).z if len(keys) > 2 else B.z
    win = [A.z, A.z] + ws + [B.z, after]                # one walk, to judge the in-between: the first still to the first dream
    for i in range(4*SEG + 1): t0 = time.time(); strip.append(harmonize(dec(along(win, i/SEG)))); dt.append(time.time() - t0)
    every = (sum(tt)/len(tt) + sum(tw) + 4*SEG*sum(dt)/len(dt))/(4*SEG)
    say(f'waypoints {" ".join(f"{x:.1f}" for x in tw)}s, decode {sum(dt)/len(dt):.2f}s: {every:.2f}s a frame; light at the dream '
          f'{look(strip[-1])[0]:.0f}, the frame before {look(strip[-2])[0]:.0f}')
    s = Image.new('RGB', (len(strip)*240, 180)); [s.paste(f.resize((240, 180)), (i*240, 0)) for i, f in enumerate(strip)]; s.save(os.path.join(out, 'walk.jpg'), quality=85)
    cols = 4; sh = Image.new('RGB', (cols*320, -(-a.sheet//cols)*240))
    for i, K in enumerate(keys[1:]): sh.paste(harmonize(dec(K.z)).resize((320, 240)), ((i % cols)*320, (i//cols)*240))
    sh.save(os.path.join(out, 'sheet.jpg'), quality=85); say(f'dream: {sum(tt)/len(tt):.1f}s on average; sheet in {out}')

def open_tap(a, feed, K0, dec):
    """The live water's plumbing: her Midjourney inbox, the upscaler, and a thread that pours frames at an even pace; the first
    still goes in at once. Returns the inbox, the frame queue, the GPU seconds a frame (ema) and the pace it sets (cadence)."""
    from harmonize import harmonize
    from upscale import Upscaler
    inbox = Inbox(os.path.abspath(a.inbox) if a.inbox else INBOX, feed.state, feed.lock); os.makedirs(inbox.path, exist_ok=True)
    feed.sweep(); feed.up = Upscaler(say)
    frames, ema = queue.Queue(QMAX), [2.3]            # ema: GPU seconds per frame, measured each dream
    def cadence(): return min(CAD[1], max(CAD[0], 1.05*ema[0]))
    def pour():                                     # one frame every cadence seconds, so the basin's crossfade ends as the next lands
        while frames.qsize() < PREROLL:
            if not TAP['on']: feed.rest()
            time.sleep(0.1)
        feed.last, feed.every, due = None, cadence(), 0.0
        while True:
            try:
                if not TAP['on']: feed.rest(); due = 0.0
                try: im, words = frames.get(timeout=0.25)
                except queue.Empty: continue
                rec = feed.prepare(harmonize(im), words)  # upscaled while the last frame is still on show
                while TAP['on'] and time.time() < due: time.sleep(min(0.1, max(0.0, due - time.time())))
                if not TAP['on']: feed.rest()
                feed.publish(rec); due = time.time() + cadence()
            except Exception as e: say(f'pour: {e}'); time.sleep(1)

    feed.every = CAD[1]                             # the first frames take ~18 s to come: a slow first beat keeps the basin from draining
    K = K0; feed.put(harmonize(dec(K.z)), 'vanitas'); say(f'the water is on; Midjourney images from {inbox.path}')
    threading.Thread(target=pour, daemon=True).start()
    return inbox, frames, ema, cadence

def flow(K, keyframe, detour, waypoint, dec, take_face, watch, OREF, dev, inbox, frames, ema, cadence):
    """The water, forever: the next keyframe, its waypoints, and every frame of the curve through them into the queue. A face
    arriving or leaving turns the walk where it is (Cut); a GPU error starts it again from the last dream."""
    import torch
    from latent import catmull
    knots, seg = [K], 0             # knots in path order: ... w3, K, w1, w2, w3, K' ...; stretch seg runs from knots[seg] to knots[seg + 1]
    first = True                    # the walk's first frame is already in the water
    jump = False                    # someone just came or went: the next dream goes straight into the water, no walk to it
    cycle, measured = 0, False      # dreams walked; whether ema holds a measured pace yet
    def turn(z, words, E, seed, ip):                    # the walk turns from this place: a knot of its own, kept by the Cut
        return Cut(Knot(z=z, words=words, E=E, pull=None, seed=seed, key=True, mj=False, ip=ip))
    def hand_back():
        if dev == 'mps': torch.mps.empty_cache()
    while True:
        try:
            wait_tap()
            t0 = time.time(); B = keyframe(K, inbox); t_key = time.time() - t0
            t_way, t_dec, made, seen = 0., 0., 0, None  # seconds dreaming its waypoints and decoding its frames; frames made; its light and warmth
            if jump:
                jump = False
                frames.put((dec(B.z), B.words))
                K = B; knots, seg, first = [K], 0, True
                say(f'{t_key:.1f}s  {B.words}   poured at once')
                continue
            faced = getattr(B, 'ip', None) is not None   # this dream is of the face at the sink
            det = detour(K, B)[0]
            nseg = SEG_F if faced else SEG
            for n in range(3):
                wait_tap()
                if OREF and not faced and take_face() is not None:   # someone arrived while the walk was being dreamed
                    at = knots[min(seg, len(knots) - 1)]
                    raise turn(at.z, at.words, getattr(at, 'E', K.E), B.seed, None)
                if n == 1 and FACES and not OREF:       # without the omni reference, the face's picture surfaces on the way, then gets its dream
                    ref = take_face()
                    if ref is not None: det = detour(K, B, ref[0])[0]
                t0 = time.time(); knots.append(waypoint(K, B, det, n)); t_way += time.time() - t0
                if n == 2: knots.append(B)
                while len(knots) > seg + 2:             # a stretch is drawn once the knot after its end exists
                    win = [knots[max(seg - 1, 0)]] + knots[seg:seg + 3]
                    path = [x.z for x in win]
                    for i in range(nseg):
                        if first and i == 0: continue   # the first still was poured at once
                        if OREF and (take_face() is not None) != faced:   # someone arrived, or left: turn from here
                            words = win[2].words.replace(' --oref you', '')
                            raise turn(catmull(i/nseg, *path), words, getattr(win[2], 'E', B.E), B.seed, getattr(B, 'ip', None))
                        wait_tap()
                        t0 = time.time(); im = dec(catmull(i/nseg, *path)); t_dec += time.time() - t0
                        if i == 0 and win[1].key and not win[1].mj: seen = watch(im)
                        frames.put((im, (win[2] if i else win[1]).words)); made += 1
                    seg += 1; first = False
                    hand_back()
            walked = max(seg - 1, 0); del knots[:walked]; seg -= walked   # keep only the knots the next stretch still curves through
            busy = t_key + t_way + t_dec                # GPU seconds this dream took
            if cycle and made and not B.mj:             # paced by dreamed stretches; her images cost no dream, and would pour too fast
                ema[0] = 0.6*ema[0] + 0.4*busy/made if measured else busy/made
                measured = True
            cycle += 1
            note = f'   last dream light {seen[0]:.0f}, warm {seen[1]:.3f}' if seen else ''
            if dev == 'mps': note += f'   GPU memory {torch.mps.driver_allocated_memory()/2**30:.1f} GB'
            say(f'{t_key:.1f}s  {B.words}   {busy/max(made, 1):.2f}s a frame (waypoints {t_way:.1f}s, decode {t_dec/max(made, 1):.2f}s each), '
                f'pouring every {cadence():.2f}s{note}')
            K = B
        except Cut as c:                            # a face came or went: the walk turns where it is, and what was queued is let go
            while True:
                try: frames.get_nowait()
                except queue.Empty: break
            K = c.args[0]; knots, seg, first = [K], 0, True; jump = True
            where = 'toward the face at the sink' if K.ip is None else 'away from it: the face at the sink has gone'
            say('the walk turns: ' + where)
        except Exception as e:                      # one GPU error must not stop the water: start again from the last dream
            say(f'the spring stumbled ({e!r}); on again from the last dream')
            hand_back()
            time.sleep(1); knots, seg, first = [K], 0, True

def main():
    a = parse_args()
    if a.log: log_to(a.log)
    serve_basin(a)

    t_wake = time.time()
    dev, OREF, dec, enc, ip_of, embed, E0, EF, NEF, dream_lat = wake(a.faces)
    taste, taste_h, looks, add_taste = learn_taste(enc)
    feed = Feed(); words_of = prompts(feed.state); rng = random.SystemRandom()   # weights and picks from the machine's entropy: no two runs alike
    if not a.sheet:                                 # her Midjourney images from earlier runs stay in the taste
        recall_midjourney(feed, taste_h, add_taste)
    take_face = watch_faces(enc, ip_of, OREF)
    drift, watch = light_watch(looks)
    keyframe, detour, waypoint = walk(feed, words_of, rng, taste, taste_h, add_taste, drift, take_face, embed, EF, NEF, dream_lat, OREF)
    pull0 = rng.randrange(len(taste))
    K0 = Knot(z=taste[pull0], words='vanitas', E=E0, pull=pull0, seed=new_seed(), key=True, mj=False, prompt=sd_prompt('vanitas'))
    say(f'awake in {time.time() - t_wake:.0f}s')
    if a.sheet:
        return contact_sheet(a, K0, keyframe, detour, waypoint, dec, looks)
    inbox, frames, ema, cadence = open_tap(a, feed, K0, dec)
    flow(K0, keyframe, detour, waypoint, dec, take_face, watch, OREF, dev, inbox, frames, ema, cadence)


if __name__ == '__main__':
    main()
