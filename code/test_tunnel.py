#!/usr/bin/env python3
# Checks of the spring's public tunnel that need no GPU, no Cloudflare and no GitHub, so they can run beside the live water:
#   python3 code/test_tunnel.py
# tunnel() runs in a child process with stand-ins for cloudflared and gh first on its PATH, and its waits cut to fractions of a second.
# The watchdog's checks talk to the stand-in over 127.0.0.1, as the spring does to cloudflared; where that is refused (a sandbox
# with no network) they are skipped and say so, and the checks of the parts still run.
#   the watchdog  cloudflared exits, or stays up with no connection to Cloudflare: it alone is started again, the pointer rewritten
#   the pointer   a write that fails is tried again, each wait twice the last, until it lands; an error line is not an address
#   the stop rule tunnels that die young are started again at a doubling wait up to a cap; one that held puts the wait back
#   the name      a tunnel whose name public DNS never carries is replaced, each next one given twice as long; a late name is waited for
#   the way out   a plain kill of the spring stops its cloudflared too
#   the log       --log keeps its file under the cap, with the part before in FILE.1
#   the agent     code/sink.sh spring writes a launch agent that runs this spring, kept awake, public, logged, and removes it
import importlib.util, json, os, plistlib, re, shutil, signal, site, socket, subprocess, sys, tempfile, threading, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
WAITS = dict(TUNNEL_LOOK=(0.05, 0.1), TUNNEL_DOWN=3, TUNNEL_AGAIN=(0.1, 0.8), TUNNEL_HELD=0.5, POINT_AGAIN=(0.1, 0.4), TUNNEL_NAMED=(1, 4), NAME_LOOK=0.05)   # the spring's own waits, cut short; TUNNEL_DOWN still longer than a stand-in takes to start on a busy Mac

# The stand-in cloudflared: each start is one life, read from plan.json (the last life repeats). It prints its address the way
# cloudflared does, answers /ready on the --metrics port with cloudflared's own body (200 with a connection, 503 without), holds
# a connection for `up` seconds, then exits ('exit') or stays up with none ('drop'), as a quick tunnel Cloudflare dropped does.
CLOUDFLARED = '''#!%s
import http.server, json, os, sys, threading, time
d = os.environ['FAKE_DIR']
with open(os.path.join(d, 'launches'), 'a') as f: f.write('%%d\\n' %% os.getpid())
lives = json.load(open(os.path.join(d, 'plan.json')))['lives']
me = lives[min(len(open(os.path.join(d, 'launches')).read().split()), len(lives)) - 1]
conns = [0]
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        code = 200 if conns[0] else 503
        self.send_response(code); self.end_headers(); self.wfile.write(json.dumps({'status': code, 'readyConnections': conns[0]}).encode())
    def log_message(self, *a): pass
port = int(sys.argv[sys.argv.index('--metrics') + 1].split(':')[1])
threading.Thread(target=http.server.HTTPServer(('127.0.0.1', port), H).serve_forever, daemon=True).start()
if me.get('error'): print('ERR failed to request quick Tunnel: Post "https://api.trycloudflare.com/tunnel": dial tcp: no route', file=sys.stderr, flush=True)
if me.get('addr'): print('INF |  https://%%s.trycloudflare.com  |' %% me['addr'], file=sys.stderr, flush=True)
if me.get('up'): conns[0] = 1; time.sleep(me['up']); conns[0] = 0
if me['then'] == 'exit': sys.exit(1)
while True: time.sleep(1)
''' % sys.executable

# The stand-in gh: GET answers what was last written (nothing yet: exit 1, as gh does on a 404); the first `gh_fail` PUTs fail the
# way GitHub does when it is down; every PUT is noted in `puts`.
GH = '''#!%s
import base64, json, os, sys
d = os.environ['FAKE_DIR']; a = sys.argv[1:]; store = os.path.join(d, 'pointer.json'); puts = os.path.join(d, 'puts')
if a[a.index('-X') + 1] == 'GET':
    if not os.path.exists(store): sys.exit(1)
    print(open(store).read()); sys.exit(0)
fields = dict(x.split('=', 1) for i, x in enumerate(a) if a[i - 1] == '-f')
n = len(open(puts).read().splitlines()) if os.path.exists(puts) else 0
ok = n >= json.load(open(os.path.join(d, 'plan.json'))).get('gh_fail', 0)
with open(puts, 'a') as f: f.write(json.dumps({'ok': ok, 'feed': json.loads(base64.b64decode(fields['content']))['feed'], 'message': fields['message']}) + '\\n')
if not ok: sys.stderr.write('gh: HTTP 503: Service Unavailable\\n'); sys.exit(1)
json.dump({'content': fields['content'], 'sha': 'sha%%d' %% n}, open(store, 'w')); print('{}')
''' % sys.executable

def feed(name): return f'https://{name}.trycloudflare.com/feed/'

def read(f):
    if not os.path.exists(f): return ''
    with open(f) as h: return h.read()

def write(f, text, mode=0o644):
    with open(f, 'w') as h: h.write(text)
    os.chmod(f, mode)

def until(cond, secs=40):
    """Wait for cond() to hold: long enough for a loaded Mac, over the moment it holds."""
    end = time.time() + secs
    while time.time() < end and not cond(): time.sleep(0.05)
    return cond()

def loopback():
    """Whether this process may listen and connect on 127.0.0.1."""
    try:
        with socket.socket() as a, socket.socket() as b: a.bind(('127.0.0.1', 0)); a.listen(1); b.connect(a.getsockname())
        return True
    except OSError: return False

def alive(pid):
    try: os.kill(pid, 0); return True
    except ProcessLookupError: return False

class Scene:
    """One spring's tunnel and no dream: tunnel() in a child process, the two stand-ins first on its PATH."""
    def __init__(self, lives, gh_fail=0, waits=WAITS, token=None, dns=None):
        self.d = tempfile.mkdtemp(prefix='tunnel_test_'); os.mkdir(os.path.join(self.d, 'bin'))
        for name, text in (('cloudflared', CLOUDFLARED), ('gh', GH)):
            write(os.path.join(self.d, 'bin', name), text, 0o755)
        write(os.path.join(self.d, 'plan.json'), json.dumps({'lives': lives, 'gh_fail': gh_fail, 'waits': waits, 'dns': dns or {}}))
        if token == 'unreadable': os.mkdir(os.path.join(self.d, 'github_token'))   # there, and open() cannot read it
        env = dict(os.environ, FAKE_DIR=self.d, PATH=os.path.join(self.d, 'bin') + os.pathsep + os.environ['PATH']); env.pop('SPRING_POINTER', None)
        self.out = open(os.path.join(self.d, 'log'), 'w')
        self.pr = subprocess.Popen([sys.executable, os.path.abspath(__file__), 'drive', self.d], env=env, stdout=self.out, stderr=subprocess.STDOUT)
    def read(self, name): return read(os.path.join(self.d, name))
    def launches(self): return [int(x) for x in self.read('launches').split()]
    def puts(self): return [json.loads(x) for x in self.read('puts').splitlines()]
    def landed(self): return [p['feed'] for p in self.puts() if p['ok']]
    def said(self, pattern): return re.findall(pattern, self.read('log'))
    def close(self):
        if self.pr.poll() is None: self.pr.kill(); self.pr.wait()
        for pid in self.launches():
            if alive(pid): os.kill(pid, signal.SIGKILL)
        self.out.close(); shutil.rmtree(self.d)

def drive(d):
    """The child: the spring's tunnel() alone, its waits cut short, the pointer written through the stand-in gh, and public DNS
    stood in for from the plan's `dns`: per tunnel name true (there, the default), false (never there), null (cannot be
    asked) or the seconds after the first ask at which it appears."""
    import spring
    spring.FEED = d                                 # no token file here, so point() goes through gh
    plan, first = json.loads(read(os.path.join(d, 'plan.json'))), {}
    for k, v in plan['waits'].items(): setattr(spring, k, tuple(v) if isinstance(v, list) else v)
    def named(host):
        a = plan['dns'].get(host.split('.')[0], True)
        return a if a is None or isinstance(a, bool) else time.time() - first.setdefault(host, time.time()) >= a
    spring.named = named
    spring.tunnel(0)
    while True: time.sleep(0.05)

@unittest.skipUnless(loopback(), "no listening on 127.0.0.1 here, so cloudflared's /ready cannot be stood in for")
class Watchdog(unittest.TestCase):
    def scene(self, *a, **k):
        s = Scene(*a, **k); self.addCleanup(s.close); return s

    def test_cloudflared_exits(self):
        s = self.scene([dict(addr='one-fake-tunnel', up=0.3, then='exit'), dict(addr='two-fake-tunnel', up=3600, then='exit')])
        self.assertTrue(until(lambda: s.landed()[-1:] == [feed('two-fake-tunnel')]), s.read('log'))
        self.assertEqual(s.landed(), [feed('one-fake-tunnel'), feed('two-fake-tunnel')])
        self.assertEqual(len(s.launches()), 2)
        self.assertTrue(s.said(r'public: cloudflared exited \(1\)'))
        self.assertIsNone(s.pr.poll(), 'the spring itself must keep running')
        self.assertEqual({p['message'] for p in s.puts()}, {'spring: where the water is now'})
        for line in s.read('log').splitlines(): self.assertRegex(line, r'^\d\d-\d\d \d\d:\d\d:\d\d ')   # every step is one dated line

    def test_no_connection_while_cloudflared_stays_up(self):
        s = self.scene([dict(addr='one-fake-tunnel', up=0.3, then='drop'), dict(addr='two-fake-tunnel', up=3600, then='exit')])
        self.assertTrue(until(lambda: s.landed()[-1:] == [feed('two-fake-tunnel')]), s.read('log'))
        first, second = s.launches()
        self.assertTrue(until(lambda: not alive(first), 10), 'the cloudflared with the dead tunnel must be stopped')
        self.assertTrue(alive(second))
        self.assertTrue(s.said(r'public: the tunnel has no connection to Cloudflare'))
        self.assertTrue(s.said(r'public: no connection for 3 s; stopping cloudflared \(pid %d\)' % first))
        self.assertIsNone(s.pr.poll())

    def test_never_restarted_while_it_holds(self):          # the control: with a connection, the same watchdog leaves cloudflared alone
        s = self.scene([dict(addr='one-fake-tunnel', up=3600, then='exit')])
        self.assertTrue(until(lambda: s.landed() == [feed('one-fake-tunnel')]), s.read('log'))
        time.sleep(2*WAITS['TUNNEL_DOWN'])
        self.assertEqual(len(s.launches()), 1); self.assertEqual(len(s.puts()), 1)

    def test_pointer_fails_twice_then_lands(self):
        s = self.scene([dict(addr='one-fake-tunnel', up=3600, then='exit')], gh_fail=2)
        self.assertTrue(until(lambda: s.landed() == [feed('one-fake-tunnel')]), s.read('log'))
        self.assertEqual([p['ok'] for p in s.puts()], [False, False, True])
        self.assertEqual(s.said(r'the pointer is tried again in ([\d.]+) s'), ['0.1', '0.2'])
        self.assertEqual(len(s.said(r'could not point here')), 2)
        self.assertEqual(len(s.launches()), 1, 'a pointer that fails must not restart cloudflared')

    def test_an_unreadable_token_leaves_the_one_tunnel_up(self):
        s = self.scene([dict(addr='one-fake-tunnel', up=3600, then='exit')], token='unreadable')
        self.assertTrue(until(lambda: len(s.said(r'the pointer is tried again in')) >= 3), s.read('log'))
        self.assertTrue(s.said(r'public basin: the token could not be read'))
        self.assertEqual(len(s.launches()), 1, 'a pointer that cannot be written must not restart, or leave behind, a cloudflared')
        self.assertTrue(alive(s.launches()[0])); self.assertIsNone(s.pr.poll())

    def test_an_address_with_no_connection_is_never_pointed_at(self):
        s = self.scene([dict(addr='never-up-tunnel', then='drop')])
        self.assertTrue(until(lambda: len(s.said(r'no connection for 3 s; stopping cloudflared')) >= 2), s.read('log'))
        self.assertEqual(s.puts(), []); self.assertTrue(s.said(r'veritas, public: https://never-up-tunnel'))

    def test_restarts_back_off(self):
        s = self.scene([dict(error=True, then='exit')])     # every cloudflared dies at once, as with the network away
        self.assertTrue(until(lambda: len(s.launches()) >= 6), s.read('log'))
        self.assertEqual(s.said(r'the next cloudflared starts in ([\d.]+) s')[:5], ['0.2', '0.4', '0.8', '0.8', '0.8'])
        self.assertEqual(s.puts(), [], 'a tunnel that never had a connection is never pointed at')

    def test_a_tunnel_that_held_puts_the_wait_back(self):
        young = dict(then='exit')
        s = self.scene([young, young, dict(addr='held-fake-tunnel', up=4.0, then='exit'), dict(addr='next-fake-tunnel', up=3600, then='exit')])
        self.assertTrue(until(lambda: s.landed()[-1:] == [feed('next-fake-tunnel')]), s.read('log'))
        self.assertEqual(s.said(r'the next cloudflared starts in ([\d.]+) s'), ['0.2', '0.4', '0.1'])

    def test_a_name_public_dns_never_carries_gets_a_new_tunnel(self):
        s = self.scene([dict(addr='one-fake-tunnel', up=3600, then='exit'), dict(addr='two-fake-tunnel', up=3600, then='exit')], dns={'one-fake-tunnel': False})
        self.assertTrue(until(lambda: s.said(r'two-fake-tunnel\.trycloudflare\.com is in public DNS') and len(s.landed()) == 2), s.read('log'))
        first, second = s.launches()
        self.assertTrue(until(lambda: not alive(first), 10), 'the cloudflared whose name never appeared must be stopped'); self.assertTrue(alive(second))
        self.assertTrue(s.said(r'one-fake-tunnel\.trycloudflare\.com is not in public DNS yet, so it reaches nobody; it is given 1 s'))
        self.assertTrue(s.said(r'one-fake-tunnel\.trycloudflare\.com is still not in public DNS; stopping cloudflared \(pid %d\) for a new name' % first))
        self.assertEqual(s.landed(), [feed('one-fake-tunnel'), feed('two-fake-tunnel')])   # the pointer is not held back for the name
        self.assertEqual(s.said(r'next cloudflared starts in ([\d.]+) s'), ['0.2'])         # an unreachable tunnel held nothing: the wait doubles
        self.assertIsNone(s.pr.poll())

    def test_each_name_given_up_doubles_the_patience(self):
        s = self.scene([dict(addr=a, up=3600, then='exit') for a in ('one-fake-tunnel', 'two-fake-tunnel', 'three-fake-tunnel', 'four-fake-tunnel', 'five-fake-tunnel')],
                       dns={'one-fake-tunnel': False, 'two-fake-tunnel': False, 'three-fake-tunnel': False, 'four-fake-tunnel': False})
        self.assertTrue(until(lambda: s.said(r'five-fake-tunnel\.trycloudflare\.com is in public DNS'), 60), s.read('log'))
        self.assertEqual(s.said(r'it is given ([\d.]+) s'), ['1', '2', '4', '4'])            # doubled up to the cap

    def test_a_name_that_appears_late_is_waited_for(self):   # the control: a slow name inside the patience costs no tunnel
        s = self.scene([dict(addr='one-fake-tunnel', up=3600, then='exit')], dns={'one-fake-tunnel': 0.4})
        self.assertTrue(until(lambda: s.said(r'one-fake-tunnel\.trycloudflare\.com is in public DNS')), s.read('log'))
        self.assertTrue(s.said(r'is not in public DNS yet')); time.sleep(1.5)
        self.assertEqual(len(s.launches()), 1); self.assertTrue(alive(s.launches()[0]))

    def test_dns_that_cannot_be_asked_costs_no_tunnel(self):
        s = self.scene([dict(addr='one-fake-tunnel', up=3600, then='exit')], dns={'one-fake-tunnel': None})
        self.assertTrue(until(lambda: s.landed() == [feed('one-fake-tunnel')]), s.read('log')); time.sleep(2.5)   # well past the patience of 1 s
        self.assertEqual(len(s.launches()), 1); self.assertTrue(alive(s.launches()[0]))
        self.assertEqual(len(s.said(r'public DNS could not be asked about one-fake-tunnel\.trycloudflare\.com')), 1)   # said, and once
        self.assertFalse(s.said(r'in public DNS'))

    def test_a_plain_kill_stops_cloudflared_too(self):
        s = self.scene([dict(addr='one-fake-tunnel', up=3600, then='exit')])
        self.assertTrue(until(lambda: s.landed() == [feed('one-fake-tunnel')]), s.read('log'))
        s.pr.terminate()
        self.assertEqual(s.pr.wait(20), 0)
        self.assertTrue(until(lambda: not alive(s.launches()[0]), 10))

class Parts(unittest.TestCase):                              # the keeper's parts alone: no process, no socket
    def quiet(self, f, *a):
        with open(os.devnull, 'w') as null:
            out, sys.stdout = sys.stdout, null
            try: return f(*a)
            finally: sys.stdout = out

    def test_an_error_line_is_not_an_address(self):
        import spring
        lines = ['ERR failed to request quick Tunnel: Post "https://api.trycloudflare.com/tunnel": dial tcp\n', 'INF |  https://one-fake-tunnel.trycloudflare.com  |\n',
                 'INF reconnected https://one-fake-tunnel.trycloudflare.com\n']
        seen, news = [], threading.Event()
        self.quiet(spring.read_address, type('P', (), {'stderr': lines}), seen, news)
        self.assertEqual(seen, ['https://one-fake-tunnel.trycloudflare.com']); self.assertTrue(news.is_set())

    def test_pointer_waits_twice_as_long_after_each_failure(self):
        import spring
        tries, answers, clock = [], [False, False, False, True], [1000.0]
        def point(feed): tries.append((clock[0], feed)); return answers[len(tries) - 1]
        old = spring.point, spring.time, spring.POINT_AGAIN
        spring.point, spring.time, spring.POINT_AGAIN = point, type('T', (), {'monotonic': staticmethod(lambda: clock[0]), 'strftime': time.strftime}), (15, 40)
        try:
            p = spring.Pointer(); p.aim('A')
            def tick(): p.tick(); p.trying.join()                       # the try is on its own thread: wait for it, so the stood-in clock decides the order
            for _ in range(200): self.quiet(tick); clock[0] += 1        # a tick a second: tried at 0, then 15, 30 and 40 s after the failures before
            p.aim('A'); self.quiet(tick)                                # the same address again asks for nothing
            self.assertEqual(tries, [(1000.0, 'A'), (1015.0, 'A'), (1045.0, 'A'), (1085.0, 'A')])
            p.aim('B'); answers.append(True); self.quiet(tick)          # a new address is tried at once
            self.assertEqual(tries[-1], (1200.0, 'B'))
        finally: spring.point, spring.time, spring.POINT_AGAIN = old

    def test_a_slow_pointer_write_does_not_hold_up_the_keeper(self):
        import spring
        gate, old = threading.Event(), spring.point
        spring.point = lambda feed: gate.wait(20)                   # GitHub hanging
        try:
            p = spring.Pointer(); p.aim('A'); t0 = time.time()
            for _ in range(5): p.tick()                             # each look at the tunnel passes straight on, and starts no second try
            self.assertLess(time.time() - t0, 1); first = p.trying
            p.tick(); self.assertIs(p.trying, first)
            gate.set(); first.join(5); self.assertEqual(p.have, 'A')
        finally: gate.set(); spring.point = old

    def test_a_token_that_is_not_text_is_a_failed_write(self):
        import spring
        d = tempfile.mkdtemp(prefix='tunnel_test_'); self.addCleanup(shutil.rmtree, d)
        with open(os.path.join(d, 'github_token'), 'wb') as f: f.write('a token'.encode('utf-16'))
        old, env = spring.FEED, os.environ.pop('SPRING_POINTER', None); spring.FEED = d
        try: self.assertIs(self.quiet(spring.point, 'https://one-fake-tunnel.trycloudflare.com/feed/'), False)
        finally:
            spring.FEED = old
            if env is not None: os.environ['SPRING_POINTER'] = env

    def test_the_answer_of_public_dns_is_read_three_ways(self):
        import http.client, ssl, spring
        class Dns:
            body, status, at = b'', 200, 'request'
            def __init__(self, host, timeout):
                if isinstance(Dns.body, Exception) and Dns.at == 'connect': raise Dns.body
                Dns.asked = host, timeout
            def request(self, method, path, headers):
                if isinstance(Dns.body, Exception): raise Dns.body
                Dns.path, Dns.headers = path, headers
            def getresponse(self): return type('R', (), {'read': staticmethod(lambda: Dns.body), 'status': Dns.status})
            def close(self): pass
        old = http.client.HTTPSConnection; http.client.HTTPSConnection = Dns
        try:
            there = b'{"Status":0,"Answer":[{"name":"x","type":1,"data":"104.16.230.132"}]}'
            for body, want in ((there, True), (b'{"Status":3}', False),
                               (b'{"Status":3,"Answer":[{"name":"x","type":5,"data":"missing.example."}]}', False),   # no such name, said with the alias it followed
                               (b'{"Status":0,"Answer":[{"name":"x","type":5,"data":"elsewhere.example."}]}', None),  # an alias and no address
                               (b'{"Status":2}', None), (b'{"Status":0}', None), (b'{"Status":0,"Answer":7}', None),
                               (b'<html>a captive portal</html>', None), (b'[]', None),
                               (OSError('no route'), None), (http.client.RemoteDisconnected('cut'), None)):
                Dns.body = body; self.assertIs(spring.named('one-fake-tunnel.trycloudflare.com'), want, body)
            self.assertEqual(Dns.path, '/dns-query?name=one-fake-tunnel.trycloudflare.com&type=A')
            self.assertEqual((Dns.asked, Dns.headers), (('1.1.1.1', 5), {'accept': 'application/dns-json'}))   # a public resolver, a short wait, the answer as JSON
            Dns.body = b'{"Status":0,"Answer":[{"name":"x","type":1}]}'; self.assertIsNone(spring.named('one-fake-tunnel.trycloudflare.com'))   # an address record with no address
            Dns.body, Dns.at = ssl.SSLError('TLS could not be set up'), 'connect'      # raised before there is a connection to close
            self.assertIsNone(spring.named('one-fake-tunnel.trycloudflare.com'))
            for body in (there, b'{"Status":3}'):                                      # a refusal is no answer, whatever its body says
                Dns.body, Dns.at, Dns.status = body, 'request', 503; self.assertIsNone(spring.named('one-fake-tunnel.trycloudflare.com'))
        finally: http.client.HTTPSConnection = old

    def test_a_name_is_asked_for_until_it_is_there_and_no_more(self):
        import spring
        asked, answers, clock = [], [None, False, False, True], [1000.0]
        def named(host): asked.append((clock[0], host)); return answers[min(len(asked), len(answers)) - 1]
        old = spring.named, spring.time, spring.NAME_LOOK, spring.TUNNEL_NAMED
        spring.named, spring.time, spring.NAME_LOOK, spring.TUNNEL_NAMED = named, type('T', (), {'monotonic': staticmethod(lambda: clock[0]), 'strftime': time.strftime}), 30, (900, 7200)
        try:
            n = spring.Name()
            def looks(address, secs):                           # a look a second; each ask is on its own thread: wait for it, so the stood-in clock decides the order
                gone = []
                for _ in range(secs): gone.append(self.quiet(n.look, address)); n.asking.join(); clock[0] += 1
                return gone
            gone = looks('https://one-fake-tunnel.trycloudflare.com', 300)
            self.assertEqual([t for t, _ in asked], [1000.0, 1030.0, 1060.0, 1090.0])   # every 30 s, and not once it is there
            self.assertEqual(set(gone), {False}); self.assertEqual(n.patience, 900)
            answers[:] = [False]*30 + [None, None, False]; asked.clear()   # the next tunnel's name never comes, and at the deadline DNS cannot be asked
            gone = looks('https://two-fake-tunnel.trycloudflare.com', 1000)
            self.assertEqual(gone.index(True), 961)             # heard missing at 1301; the asks of 2200 and 2230 got no answer, which gives nothing up; given up on the answer to 2260's
            self.assertEqual(n.patience, 1800)                  # and the next is given twice as long
            answers[:] = [True]; looks('https://three-fake-tunnel.trycloudflare.com', 2)
            self.assertEqual(n.patience, 900)                   # a name that appears puts the patience back
        finally: spring.named, spring.time, spring.NAME_LOOK, spring.TUNNEL_NAMED = old

    def test_an_answer_counts_from_when_it_was_asked(self):   # read after a gap in the connection, an old "no" gives up nothing it did not cover
        import spring
        clock, there = [0.0], [False]
        old = spring.named, spring.time, spring.NAME_LOOK, spring.TUNNEL_NAMED
        spring.named, spring.time, spring.NAME_LOOK, spring.TUNNEL_NAMED = (lambda host: there[0]), type('T', (), {'monotonic': staticmethod(lambda: clock[0]), 'strftime': time.strftime}), 30, (900, 7200)
        try:
            n, a = spring.Name(), 'https://one-fake-tunnel.trycloudflare.com'
            def look(): g = self.quiet(n.look, a); n.asking.join(); return g
            for clock[0] in (0.0, 1.0, 880.0): self.assertFalse(look())      # missing from the first ask; asked again at 880, inside the patience
            there[0] = True; clock[0] = 950.0                               # the name appears; no look for 70 s, as when the connection drops
            self.assertFalse(look(), 'the "no" asked at 880 must not give the tunnel up at 950')
            clock[0] = 951.0; self.assertFalse(look()); self.assertTrue(n.there)
        finally: spring.named, spring.time, spring.NAME_LOOK, spring.TUNNEL_NAMED = old

    def test_a_slow_answer_from_dns_does_not_hold_up_the_keeper(self):
        import spring
        gate, old = threading.Event(), spring.named
        spring.named = lambda host: gate.wait(20) and None          # public DNS hanging
        try:
            n, t0 = spring.Name(), time.time()
            for _ in range(5): self.assertFalse(n.look('https://one-fake-tunnel.trycloudflare.com'))   # each look passes straight on
            self.assertLess(time.time() - t0, 1); first = n.asking
            n.look('https://one-fake-tunnel.trycloudflare.com'); self.assertIs(n.asking, first)        # and starts no second ask
        finally: gate.set(); spring.named = old; first.join(5)

    def test_cloudflared_is_stopped_however_the_watch_ends(self):
        import spring
        d = tempfile.mkdtemp(prefix='tunnel_test_'); self.addCleanup(shutil.rmtree, d); exe = os.path.join(d, 'cloudflared')
        write(exe, '#!/bin/sh\nexec sleep 60\n', 0o755)
        class Port:                                              # the free-port pick without a socket, so this runs where none is allowed
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def bind(self, a): pass
            def getsockname(self): return ('127.0.0.1', 1)
        def watch(*a): raise PermissionError('something in the watch failed')
        old = socket.socket, spring.watch_tunnel; socket.socket, spring.watch_tunnel = Port, watch
        try:
            now = []
            with self.assertRaises(PermissionError): self.quiet(spring.one_tunnel, exe, 0, now, spring.Pointer(), spring.Name())
            self.assertIsNotNone(now[0].poll(), 'the cloudflared that was started must be stopped')
            self.assertEqual(self.quiet(spring.one_tunnel, os.path.join(d, 'not-there'), 0, now, spring.Pointer(), spring.Name()), 0.)   # one that cannot start is a tunnel that held 0 s
        finally: socket.socket, spring.watch_tunnel = old

class Log(unittest.TestCase):
    def test_log_stays_under_its_cap(self):
        d = tempfile.mkdtemp(prefix='tunnel_test_'); self.addCleanup(shutil.rmtree, d); f = os.path.join(d, 'logs', 'spring.log')
        os.mkdir(os.path.dirname(f)); write(f, 'left by a spring that died young\n'*100)   # over the cap before this one starts
        code = ("import sys, time; sys.path.insert(0, %r); import spring; spring.log_to(%r, cap=2000, every=0.05)\n"
                "for i in range(120): print('line %%03d ' %% i + 'x'*91, flush=True); time.sleep(0.01)\n"
                "sys.stderr.write('the last word\\n'); time.sleep(0.3)") % (HERE, f)
        r = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, '', ''))   # all of it went to the file
        now, before = read(f).encode(), read(f + '.1').encode()
        self.assertLess(len(now), 2000 + 2000); self.assertGreater(len(before), 2000)
        self.assertNotIn(b'\0', now)                                          # emptied, not a hole
        self.assertTrue(now.endswith(b'the last word\n') or now == b'', now[-80:])
        kept = [x for x in (before + now).decode().splitlines() if x.startswith('line')]   # FILE.1 is the part before the last emptying, whole lines, in order
        self.assertTrue(all(len(x) == 100 for x in kept)); self.assertGreater(len(kept), 20)
        self.assertEqual([int(x[5:8]) for x in kept], list(range(int(kept[0][5:8]), int(kept[0][5:8]) + len(kept))))

@unittest.skipUnless(sys.platform == 'darwin' and all(importlib.util.find_spec(m) for m in ('torch', 'diffusers')) and shutil.which('cloudflared'), 'the agent is for a Mac that can dream in public')
class Agent(unittest.TestCase):
    def test_sink_sh_spring_writes_and_removes_the_agent(self):
        d = tempfile.mkdtemp(prefix='tunnel_test_'); self.addCleanup(shutil.rmtree, d); os.mkdir(os.path.join(d, 'bin'))
        write(os.path.join(d, 'bin', 'launchctl'), '#!/bin/sh\necho "$@" >> "%s/launchctl.calls"\n[ "$1" != print ]\n' % d, 0o755)   # stands in for launchctl: notes each call; nothing is loaded
        env = dict(os.environ, HOME=d, PATH=os.path.join(d, 'bin') + os.pathsep + os.environ['PATH'], PYTHONUSERBASE=site.getuserbase())   # a home of its own; the packages stay findable
        r = subprocess.run(['bash', os.path.join(HERE, 'sink.sh'), 'spring'], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        agent = os.path.join(d, 'Library', 'LaunchAgents', 'vanitas.veritas.spring.plist'); log = os.path.join(d, 'Library', 'Logs', 'vanitas', 'vanitas.veritas.spring.log')
        p = plistlib.loads(read(agent).encode()); args = p['ProgramArguments']
        self.assertEqual(args[:2] + args[3:], ['/usr/bin/caffeinate', '-i', 'code/spring.py', '--public', '--log', log])
        self.assertTrue(os.path.isabs(args[2]) and os.access(args[2], os.X_OK), args[2])
        self.assertEqual((p['RunAtLoad'], p['KeepAlive'], p['ThrottleInterval'], p['WorkingDirectory'], p['StandardErrorPath']), (True, True, 120, ROOT, log))
        self.assertEqual(p['EnvironmentVariables'], {'PATH': env['PATH']})     # the tools the installer found are the tools the agent finds
        again = subprocess.run(['bash', os.path.join(HERE, 'sink.sh'), 'restart'], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual((again.returncode, again.stdout.strip()), (1, 'Nothing to restart: not installed.'))   # the stand-in launchctl has nothing loaded
        self.assertIn(f'bootstrap gui/{os.getuid()} {agent}', read(os.path.join(d, 'launchctl.calls')))
        self.assertIn('at login, not at power-on', r.stdout)
        r = subprocess.run(['bash', os.path.join(HERE, 'sink.sh'), 'remove'], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertFalse(os.path.exists(agent))
        self.assertIn(f'bootout gui/{os.getuid()}/vanitas.veritas.spring', read(os.path.join(d, 'launchctl.calls')))

if __name__ == '__main__':
    if sys.argv[1:2] == ['drive']: drive(sys.argv[2])
    unittest.main()
