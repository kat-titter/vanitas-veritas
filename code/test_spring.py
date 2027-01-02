#!/usr/bin/env python3
# Checks of the spring that need no GPU, no model and no installed package, so they can run beside the live water or on a clean
# machine:   python3 code/test_spring.py
#   the walk     flow() driven by stand-in dreams: the order of every frame, detour and turn, pinned (WALK below)
#   the settings the page's copy of the walk length (verse/sync.html, WALK_FRAMES) against 4*SEG here
#   the feed     what a basin may fetch; frames left by an unclean stop; a failed upscale says why in one line, still writes its
#                frame, and does not hold the pour while a new upscaler loads
#   the way out  a frame is decoded in half precision, and in full precision again when that does not come out finite
#   the words    every prompt once before any repeats
import contextlib, hashlib, importlib.util, io, multiprocessing, os, queue, re, subprocess, sys, tempfile, threading, time, types, unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

# flow() and latent.py touch torch only to hand GPU memory back and to switch gradients off: a stand-in keeps these checks at a
# few MB instead of loading torch beside the live spring.
EVENTS = []
torch = types.ModuleType('torch')
torch.no_grad = lambda: (lambda f: f)
torch.mps = types.SimpleNamespace(empty_cache=lambda: EVENTS.append(('gpu memory handed back',)), driver_allocated_memory=lambda: 3*2**30)
sys.modules['torch'] = torch
# latent.py also imports numpy and Pillow at its top, for the VAE; the walk uses neither. Where they are not installed a stand-in
# lets the walk be checked on the standard library alone, and the two checks that write a real JPEG are skipped.
HAVE_PIL, HAVE_NUMPY = importlib.util.find_spec('PIL') is not None, importlib.util.find_spec('numpy') is not None
if not HAVE_NUMPY: sys.modules['numpy'] = types.ModuleType('numpy')
if not HAVE_PIL: sys.modules['PIL'] = types.ModuleType('PIL'); sys.modules['PIL'].Image = None
import latent, spring, upscale
from spring import Knot

np = latent.np                  # numpy, or its stand-in where it is not installed (the checks that need it are skipped)
WALK = 'b206f6fab807'           # the pinned walk: change it only when a change to flow() is meant to change what is poured or logged

class Done(BaseException): pass  # the stand-in keyframe ends a run with this; flow() lets it through (it catches Exception only)

class Clock:
    """Time that moves half a second at every look, so the pace flow() measures is the same on every run."""
    def __init__(self): self.t = 1000.0
    def time(self): self.t += 0.5; return self.t
    def strftime(self, fmt): return 'HH:MM:SS'
    def sleep(self, s): self.t += s

class Frames(queue.Queue):
    def put(self, item): EVENTS.append(('frame',) + item); super().put(item)
    def get_nowait(self): item = super().get_nowait(); EVENTS.append(('let go',) + item); return item

def run_flow(dreams, oref=False, face_at=(), stumble_at=None, mj_at=None, camera_frame=False):
    """flow() for a number of dreams with stand-ins for the model: a latent is one number, a picture is that number.
    face_at: the looks at the camera (counted) that find a face; stumble_at: the waypoint that fails; mj_at: the dream that is
    one of her Midjourney pictures; camera_frame: a frame is waiting from the sink's camera (the path without an omni reference)."""
    del EVENTS[:]; n = {'look': 0, 'key': 0, 'way': 0}
    def take_face():
        n['look'] += 1
        return (0.25, 'their face') if any(a <= n['look'] < b for a, b in face_at) else None
    def keyframe(K, inbox=None):
        n['key'] += 1
        if n['key'] > dreams: raise Done()
        if n['key'] == mj_at: return Knot(z=float(n['key']), words=f"midjourney {n['key']}", E=n['key'], pull=0, seed=n['key'], key=True, mj=True, prompt='p')
        ref = take_face() if oref else None
        return Knot(z=n['key'] + 0.125, words=f"dream {n['key']}" + (' --oref you' if ref else ''), E=n['key'], pull=1, seed=n['key'], key=True, mj=False,
                    prompt='p', ip=ref[1] if ref else None)
    def detour(A, B, target=None):
        EVENTS.append(('detour', A.z, B.z, target)); return (A.z + B.z)/2 + (target or 0), 0.3, None
    def waypoint(A, B, det, i):
        n['way'] += 1
        if n['way'] == stumble_at: raise RuntimeError('MPS backend out of memory')
        return Knot(z=A.z + (B.z - A.z)*spring.WP_F[i] + det/64, words=B.words, key=False, mj=False)
    def watch(im): EVENTS.append(('light watched', im)); return 100.0, 0.02
    K0 = Knot(z=0.0, words='vanitas', E=0, pull=0, seed=0, key=True, mj=False, prompt='p')
    said, ema, real = io.StringIO(), [2.3], spring.time
    spring.time = Clock(); spring.FACES[:] = [b'a frame'] if camera_frame else []
    try:
        with contextlib.redirect_stdout(said):
            spring.flow(K0, keyframe, detour, waypoint, lambda z: round(z, 9), take_face, watch, oref, 'mps', None, Frames(), ema, lambda: 2.5)
    except Done: pass
    finally: spring.time = real; del spring.FACES[:]
    return list(EVENTS), said.getvalue(), ema

RUNS = {                        # between them: a plain walk, a GPU error, her own picture, a face that comes and goes, a face blended in
    'plain': dict(dreams=4),
    'stumble': dict(dreams=4, stumble_at=5),
    'midjourney': dict(dreams=4, mj_at=2),
    'face comes while waypoints are dreamed': dict(dreams=6, oref=True, face_at=[(3, 40)]),
    'face comes mid-stretch and leaves': dict(dreams=7, oref=True, face_at=[(12, 30)]),
    'face without the omni reference': dict(dreams=3, camera_frame=True, face_at=[(1, 99)]),
}

class Walk(unittest.TestCase):
    def test_walk_is_pinned(self):
        told = {name: run_flow(**kw) for name, kw in RUNS.items()}
        said = ''.join(t[1] for t in told.values())
        for phrase in ('poured at once', 'toward the face at the sink', 'the face at the sink has gone', 'the spring stumbled'):
            self.assertIn(phrase, said)                                   # the runs reach every turn flow() can take
        self.assertEqual(hashlib.sha1(repr(told).encode()).hexdigest()[:12], WALK)
    def test_a_plain_walk_pours_every_frame_once(self):
        events, _, _ = run_flow(dreams=4)
        frames = [e for e in events if e[0] == 'frame']
        self.assertEqual(len(frames), 4*(4*spring.SEG) - 1 - spring.SEG)  # the first still was poured before the walk began; the last
                                                                          # stretch waits for the knot after its end (the next dream's first waypoint)
        self.assertEqual([f[1] for f in frames], sorted(f[1] for f in frames))   # stand-in latents only ever rise: nothing out of order

class Settings(unittest.TestCase):
    def test_page_times_its_bloom_by_the_springs_walk(self):
        page = open(os.path.join(ROOT, 'verse', 'sync.html')).read()
        self.assertEqual(int(re.search(r'WALK_FRAMES = (\d+)', page).group(1)), 4*spring.SEG)

class TheFeed(unittest.TestCase):
    def test_a_basin_may_fetch_only_the_note_and_the_frames(self):
        for ok in ('/feed/now.json', '/feed/f000123.jpg', '/feed/f000123_s.jpg', '/feed/f1000000.jpg', '/feed/f1000000_s.jpg'):
            self.assertTrue(spring.SHOWN.match(ok), ok)             # frame 1,000,000 has seven digits: f'{seq:06d}' pads, it never cuts
        for no in ('/feed/key', '/feed/state.json', '/feed/github_token', '/feed/../code/spring.py', '/feed/f123.jpg', '/feed/.now.json', '/feed/f0000007.jpg'):
            self.assertFalse(spring.SHOWN.match(no), no)
    def feed_of(self, names, then):
        """A feed folder holding these files, with its newest frame noted as 100; then(feed, folder) looks at it."""
        real = spring.FEED
        with tempfile.TemporaryDirectory() as d:
            spring.FEED = d
            try:
                for name in names: open(os.path.join(d, name), 'w').write('{"i": 3, "seq": 100}')
                return then(spring.Feed(), d)
            finally: spring.FEED = real
    KEPT = ['key', 'state.json', 'sheet.jpg', 'f000041.jpg', 'f000041_s.jpg', 'f000100.jpg', 'f000100_s.jpg']   # the last 60 are 41 to 100
    STALE = ['f000007.jpg', 'f000007_s.jpg', 'f000040.jpg']
    def test_frames_left_by_an_unclean_stop_go_where_the_water_is_poured(self):
        def then(feed, d):
            self.assertEqual(feed.seq, 100); self.assertEqual(sorted(os.listdir(d)), sorted(self.KEPT + self.STALE))   # a --sheet run stops here
            feed.sweep(); self.assertEqual(sorted(os.listdir(d)), sorted(self.KEPT))
        self.feed_of(self.KEPT + self.STALE, then)
    def test_a_frame_that_cannot_be_removed_is_no_reason_not_to_start(self):
        def then(feed, d):
            remove, said = os.remove, io.StringIO()
            def locked(path):
                if path.endswith('f000040.jpg'): raise PermissionError(13, 'Permission denied')
                remove(path)
            spring.os.remove = locked
            try:
                with contextlib.redirect_stdout(said): feed.sweep()
            finally: spring.os.remove = remove
            self.assertEqual(sorted(os.listdir(d)), sorted(self.KEPT + ['f000040.jpg'])); self.assertIn('f000040.jpg could not be removed', said.getvalue())
        self.feed_of(self.KEPT + self.STALE, then)
    def test_frame_names_past_six_digits(self):
        def then(feed, d):
            self.assertEqual(feed.seq, 1000003)                     # read from the newest frame on disk, though the note says 100
            feed.sweep(); self.assertEqual(sorted(os.listdir(d)), ['f0000007.jpg', 'f1000003.jpg', 'f9000000.jpeg', 'state.json'])
        self.feed_of(['state.json', 'f999940.jpg', 'f999940_s.jpg', 'f1000003.jpg', 'f0000007.jpg', 'f9000000.jpeg'], then)   # the last two: not names the spring writes
    def test_words(self):
        self.assertEqual(spring.sd_prompt('vanitas [skull, soap bubble]'), 'vanitas, skull, clear glass soap bubble, ' + spring.STYLE)

class Pipe:
    """The pipe to an upscaler that answers every frame the same way (None: not at all; an exception: the pipe has broken)."""
    def __init__(self, answer): self.answer = answer
    def send(self, job):
        if isinstance(self.answer, Exception): raise self.answer
    def poll(self, secs): return self.answer is not None
    def recv(self): return self.answer
    def close(self): pass

class NewPipe(Pipe):
    """The pipe to an upscaler that has just been started: its first word is its hello, said only once its model has loaded
    (the test sets `loaded`); EOFError as the hello is an upscaler that died while loading. After the hello it answers 'ok'."""
    def __init__(self, hello): super().__init__('ok'); self.first, self.loaded, self.greeted = hello, threading.Event(), False
    def poll(self, secs): return self.greeted or self.loaded.wait(secs)
    def recv(self):
        if self.greeted: return self.answer
        self.greeted = True
        if self.first is EOFError: raise EOFError()
        return self.first

class NoThreads:
    """While it is in use the Mac has no thread to give: starting one raises, as Python does when the OS refuses (first: what
    happens just before it does)."""
    def __init__(self, first=lambda: None): self.first = first
    def __enter__(self): self.real, threading.Thread.start = threading.Thread.start, lambda thread: (self.first(), self.refuse(thread))
    def __exit__(self, *a): threading.Thread.start = self.real
    @staticmethod
    def refuse(thread): raise RuntimeError("can't start new thread")

class NoProcesses:
    """Stands in for multiprocessing while it is in use: no process is started, and every pipe and every kill is kept to look at.
    hellos: what each new upscaler says first, in turn; loads: whether its model loads at once (else when the test says)."""
    def __init__(self, hellos, loads): self.hellos, self.loads, self.pipes, self.killed = list(hellos), list(loads), [], []
    def __enter__(self): self.real, multiprocessing.get_context = multiprocessing.get_context, lambda how: self; return self
    def __exit__(self, *a):
        multiprocessing.get_context = self.real
        for pipe in self.pipes: pipe.loaded.set()   # no thread is left waiting for a hello
    def Pipe(self):
        pipe = NewPipe(self.hellos.pop(0)); self.pipes.append(pipe)
        if self.loads.pop(0): pipe.loaded.set()
        return pipe, types.SimpleNamespace(close=lambda: None)
    def Process(self, **kw):
        n = len(self.pipes); return types.SimpleNamespace(start=lambda: None, is_alive=lambda: True, kill=lambda: self.killed.append(n))
    def started(self, n):
        """Waits (5 s at most) for the nth upscaler to have been started: a new one is started on a thread of its own."""
        end = time.monotonic() + 5
        while len(self.pipes) < n and time.monotonic() < end: time.sleep(0.01)
        return len(self.pipes)

COREML = """error: {
    NSLocalizedDescription = "Unable to compute the prediction using ML Program.";
    NSUnderlyingError = "Error Domain=com.apple.appleneuralengine Code=8 \\"status=0x2 : statusType=0x9: Program Inference error\\" UserInfo={NSLocalizedDescription=status=0x2 : statusType=0x9: Program Inference error} (11)";
}"""                            # the shape of what Core ML says when the Neural Engine refuses a frame: several lines, the reason told twice

def sizes(*files):
    """The size of each JPEG that was written."""
    from PIL import Image
    found = []
    for f in files:
        if os.path.exists(f):
            with Image.open(f) as im: found.append(im.size)
    return found

@unittest.skipUnless(HAVE_PIL, 'needs Pillow: these write a frame as a real JPEG')
class TheUpscaler(unittest.TestCase):
    def write(self, answer, frames=0):
        from PIL import Image
        up = upscale.Upscaler.__new__(upscale.Upscaler)                   # no process, no model: only the hand-over
        up.conn, up.proc, up.frames, up.took, up.start, up.plain = Pipe(answer), types.SimpleNamespace(kill=lambda: None), frames, 0., lambda: None, 0
        up.say = print
        said = io.StringIO()
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(said):
            big, small = os.path.join(d, 'big.jpg'), os.path.join(d, 'small.jpg')
            up.write(Image.new('RGB', (8, 6)), big, small)
            written = sizes(big, small)
        return said.getvalue(), written
    def test_a_failed_upscale_says_why_and_still_writes_the_frame(self):
        for answer, why in (('error: [Errno 28] No space left on device', 'No space left on device'), (None, 'no answer in 20 s'),
                            (BrokenPipeError(32, 'Broken pipe'), 'BrokenPipeError')):   # the last: an upscaler that has died
            said, sizes = self.write(answer)
            self.assertIn(why, said); self.assertEqual(sizes, [(32, 24), (16, 12)])
    def test_a_frame_the_engine_wrote_at_the_second_asking_is_an_upscaled_frame(self):
        said, sizes = self.write(upscale.TWICE + COREML[len('error: '):])
        self.assertRegex(said, r'^upscale: the engine refused a frame once \(.*Program Inference error.*\); asked again, it wrote it\n$')
        self.assertEqual(sizes, [])                                       # not enlarged plainly, and no new upscaler: start() here writes nothing
    def test_a_good_upscale_says_nothing(self):
        self.assertEqual(self.write('ok'), ('', []))                      # the stand-in upscaler wrote no file, and nothing was enlarged plainly
    def test_every_500th_frame_says_the_pace(self):
        said, sizes = self.write('ok', frames=499)
        self.assertRegex(said, r'^upscale: \d+\.\d\ds a frame over the last 500\n$'); self.assertEqual(sizes, [])
    def pour(self, up, d):
        """One frame through write(), as the pour thread does it; fails if write() has not come back in 5 s. Returns the sizes written."""
        from PIL import Image
        big, small = os.path.join(d, 'big.jpg'), os.path.join(d, 'small.jpg')
        for f in (big, small):
            if os.path.exists(f): os.remove(f)
        raised = []
        def write():
            try: up.write(Image.new('RGB', (8, 6)), big, small)
            except Exception as e: raised.append(e)
        t = threading.Thread(target=write, daemon=True); t.start(); t.join(5)
        self.assertFalse(t.is_alive(), 'write() is waiting: the pour is held'); self.assertEqual(raised, [])
        return sizes(big, small)
    def test_a_new_upscaler_loads_beside_the_pour(self):
        lines, plain = [], [(32, 24), (16, 12)]
        with NoProcesses(['Neural Engine', 'Neural Engine'], loads=[True, False]) as mp, tempfile.TemporaryDirectory() as d:
            up = upscale.Upscaler(lines.append)                           # the first load is waited for
            self.assertEqual(self.pour(up, d), []); self.assertEqual(lines, ['upscale: Real-ESRGAN x4 on the Neural Engine'])
            mp.pipes[0].answer = COREML                                   # the Neural Engine refuses a frame; the next model is still loading
            self.assertEqual(self.pour(up, d), plain)                     # held by neither: this is the check that fails if write() waits
            self.assertEqual((mp.started(2), mp.killed), (2, [1]))        # the failed upscaler killed, one new one started
            self.assertEqual(len(lines), 2); self.assertNotIn('\n', lines[1]); self.assertEqual(lines[1].count('Program Inference error'), 1)
            self.assertEqual([self.pour(up, d), self.pour(up, d)], [plain, plain])   # frames go on, enlarged plainly, while it loads
            self.assertEqual((len(mp.pipes), mp.killed, len(lines)), (2, [1], 2))    # and no second upscaler is started beside it
            mp.pipes[1].loaded.set(); up.loading.join(5)
            self.assertEqual(self.pour(up, d), [])                        # upscaled again
            self.assertEqual(lines[2:], ['upscale: Real-ESRGAN x4 on the Neural Engine', 'upscale: back, after 3 frames enlarged plainly'])
            self.assertEqual((len(mp.pipes), mp.killed), (2, [1]))
    def test_an_upscaler_that_does_not_start_is_not_tried_again_at_every_frame(self):
        lines, plain = [], [(32, 24), (16, 12)]
        with NoProcesses([EOFError, 'Neural Engine'], loads=[True, False]) as mp, tempfile.TemporaryDirectory() as d:
            up = upscale.Upscaler(lines.append)                           # it died while loading
            self.assertEqual(mp.killed, [1]); self.assertIn('did not start', lines[-1])
            self.assertEqual(self.pour(up, d), plain); time.sleep(0.05); self.assertEqual(len(mp.pipes), 1)   # inside a load's deadline: no new try
            up.began -= upscale.LOAD_S + 1                                # a load's deadline later
            self.assertEqual(self.pour(up, d), plain); self.assertEqual(mp.started(2), 2)                     # the next one is started
            mp.pipes[1].loaded.set(); up.loading.join(5); self.assertEqual(self.pour(up, d), []); self.assertEqual(mp.killed, [1])
    def test_a_frame_is_still_written_when_no_new_upscaler_can_be_started(self):
        lines = []
        with NoProcesses(['Neural Engine', 'Neural Engine'], loads=[True, False]) as mp, tempfile.TemporaryDirectory() as d:
            up = upscale.Upscaler(lines.append); mp.pipes[0].answer = COREML
            def no_room(**kw): raise BlockingIOError(35, 'Resource temporarily unavailable')
            mp.Process = no_room                                          # the Mac will not start another process
            self.assertEqual(self.pour(up, d), [(32, 24), (16, 12)]); up.loading.join(5)
            self.assertIn('BlockingIOError', lines[-2]); self.assertIn('did not start', lines[-1])
            self.assertEqual(self.pour(up, d), [(32, 24), (16, 12)])      # and the frames after it
    def test_a_frame_is_still_written_when_no_thread_can_be_started_for_the_new_upscaler(self):
        from PIL import Image
        lines = []
        with NoProcesses(['Neural Engine', 'Neural Engine'], loads=[True, True]) as mp, tempfile.TemporaryDirectory() as d:
            up = upscale.Upscaler(lines.append); mp.pipes[0].answer = COREML
            big, small = os.path.join(d, 'big.jpg'), os.path.join(d, 'small.jpg')
            with NoThreads():                                             # the pour is called here itself: no thread to run it on either
                for _ in range(2): up.write(Image.new('RGB', (8, 6)), big, small); self.assertEqual(sizes(big, small), [(32, 24), (16, 12)])
                self.assertIn('no thread for the new upscaler', lines[-1]); self.assertEqual(len(lines), 3)   # hello, failed, no thread: once
                up.began -= upscale.LOAD_S + 1; up.write(Image.new('RGB', (8, 6)), big, small)   # a load's deadline on: tried again
                self.assertEqual(len(lines), 4)
            up.began -= upscale.LOAD_S + 1; self.pour(up, d); self.assertEqual(mp.started(2), 2)   # threads are back: a new upscaler starts
        with NoThreads(): self.assertIsNone(upscale.Upscaler(lines.append).conn)   # at the spring's start too: plain frames, not a crash
    def test_a_plain_frame_that_cannot_be_written_still_leaves_a_new_upscaler_loading(self):
        lines = []
        with NoProcesses(['Neural Engine', 'Neural Engine'], loads=[True, False]) as mp:
            up = upscale.Upscaler(lines.append); mp.pipes[0].answer = COREML
            with self.assertRaises(NotADirectoryError): up.write(__import__('PIL.Image').Image.new('RGB', (8, 6)), __file__ + '/big.jpg', 'small.jpg')
            self.assertEqual(mp.started(2), 2); self.assertIsNone(up.conn)   # not the closed pipe of the upscaler that was killed

STOP = """
import multiprocessing, operator, signal, sys, time
sys.path.insert(0, sys.argv[1])
import upscale
upscale._work = operator.methodcaller('recv')             # a new upscaler that is still loading: alive, no hello yet
signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))     # as the spring's tunnel() does
up = upscale.Upscaler.__new__(upscale.Upscaler); up.say = lambda *a: print(*a, flush=True)
up.start(); time.sleep(0.5); assert multiprocessing.active_children(), 'no upscaler was started: this stop would show nothing'
print('stopping', flush=True); signal.raise_signal(signal.SIGTERM)
"""                             # a spring that is told to stop while a new upscaler loads, as a program of its own

def stop(): upscale.stopping.append(True)                 # as the hook does at exit, before multiprocessing ends the upscaler's process

class Frame:
    """A frame, without Pillow."""
    size = (8, 6)
    def convert(self, mode): return self
    def tobytes(self): return bytes(8*6*3)

class Stopping(unittest.TestCase):
    def tearDown(self): upscale.stopping.clear()
    def test_a_new_upscaler_that_is_loading_at_the_stop_is_not_spoken_of(self):
        for hello in (EOFError, 'Neural Engine'):                         # ended by the stop; or its hello was already on its way
            lines = []
            with NoProcesses([hello], loads=[False]) as mp:
                up = upscale.Upscaler.__new__(upscale.Upscaler); up.say = lines.append
                up.start(); self.assertEqual(mp.started(1), 1)
                stop(); mp.pipes[0].loaded.set(); up.loading.join(5); self.assertEqual(lines, [])
            upscale.stopping.clear()
    def test_a_stop_during_a_failed_upscale_starts_no_new_upscaler(self):
        lines = []
        with NoProcesses(['Neural Engine', 'Neural Engine'], loads=[True, True]) as mp:
            up = upscale.Upscaler(lines.append); up.enlarge = lambda *a: None
            mp.pipes[0].answer, mp.pipes[0].close = 'error: refused', stop   # the stop begins once write() has found the spring running
            up.write(Frame(), 'big.jpg', 'small.jpg'); up.loading.join(5)
            self.assertEqual((len(mp.pipes), up.conn, len(lines)), (1, None, 2))   # the lines: the first hello, the failure
            up.began -= upscale.LOAD_S + 1; up.write(Frame(), 'big.jpg', 'small.jpg'); up.loading.join(5)   # nor a load's deadline later
            self.assertEqual((len(mp.pipes), up.conn, len(lines)), (1, None, 2))
    def test_the_stop_waits_for_a_process_that_is_being_started(self):
        """So multiprocessing, which ends the spring's processes after the stop is marked, has every one that was started: a process
        started after that would be left running, loading a model, with no spring."""
        in_start, let_go = threading.Event(), threading.Event()
        with NoProcesses(['Neural Engine'], loads=[True]) as mp:
            process = mp.Process
            def slow_to_start(**kw):
                proc = process(**kw); proc.start = lambda: (in_start.set(), let_go.wait(5)); return proc
            mp.Process = slow_to_start
            up = upscale.Upscaler.__new__(upscale.Upscaler); up.say = lambda *a: None
            up.start(); self.assertTrue(in_start.wait(5))
            hook = threading.Thread(target=upscale.stop, daemon=True); hook.start(); hook.join(0.2)
            self.assertEqual((hook.is_alive(), upscale.stopping), (True, []))   # held: the process is not yet one multiprocessing knows
            let_go.set(); hook.join(5); up.loading.join(5)
            self.assertEqual((hook.is_alive(), upscale.stopping), (False, [True]))
    def line_being_written(self):
        """An upscaler whose log line has begun and does not end until `let_go` is set: (the lines begun, let_go, its thread)."""
        begun, in_say, let_go = [], threading.Event(), threading.Event()
        def slow(line): begun.append(line); in_say.set(); let_go.wait(5)
        up = upscale.Upscaler.__new__(upscale.Upscaler); up.say = slow
        t = threading.Thread(target=lambda: (up.tell('one'), up.tell('two')), daemon=True); t.start(); self.assertTrue(in_say.wait(5))
        return begun, let_go, t
    def test_the_stop_waits_for_a_line_that_is_being_written(self):
        begun, let_go, t = self.line_being_written()
        hook = threading.Thread(target=upscale.stop, daemon=True); hook.start(); hook.join(0.2)
        held = hook.is_alive(), list(upscale.stopping); let_go.set(); hook.join(5); t.join(5)
        self.assertEqual(held, (True, [])); self.assertEqual((hook.is_alive(), upscale.stopping), (False, [True]))
        up = upscale.Upscaler.__new__(upscale.Upscaler); up.say = begun.append; up.tell('after'); self.assertNotIn('after', begun)
    def test_a_line_that_never_ends_does_not_hold_the_exit(self):
        begun, let_go, t = self.line_being_written()
        with unittest.mock.patch.object(upscale, 'STOP_S', 0.1):
            hook = threading.Thread(target=upscale.stop, daemon=True); hook.start(); hook.join(3)
        ended = not hook.is_alive(); let_go.set(); t.join(5)
        self.assertTrue(ended, 'the exit is held'); self.assertEqual((upscale.stopping, begun), ([True], ['one']))   # marked all the same
    def test_no_thread_for_a_new_upscaler_as_the_spring_stops_is_not_spoken_of(self):
        lines = []
        up = upscale.Upscaler.__new__(upscale.Upscaler); up.say = lines.append
        with NoThreads(first=stop): up.start()                            # Python refuses a new thread once it is shutting down
        self.assertEqual((lines, up.conn), ([], None))
    def test_nothing_is_said_of_a_frame_answered_as_the_spring_stops(self):
        lines = []; stop()
        up = upscale.Upscaler.__new__(upscale.Upscaler)
        up.conn, up.say, up.frames, up.took, up.plain = Pipe(upscale.TWICE + 'RuntimeError: refused'), lines.append, 499, 0., 3
        up.write(types.SimpleNamespace(convert=lambda mode: types.SimpleNamespace(tobytes=lambda: b'', size=(8, 6))), 'big.jpg', 'small.jpg')
        self.assertEqual((lines, up.frames), ([], 500))                   # asked twice, back, the pace: three lines on another day
    @unittest.skipUnless(HAVE_PIL, 'needs Pillow: the frame is written as a real JPEG')
    def test_an_upscale_cut_short_by_the_stop_is_written_plainly_and_starts_nothing(self):
        from PIL import Image
        lines, started = [], []; stop()
        up = upscale.Upscaler.__new__(upscale.Upscaler)
        up.conn, up.proc, up.plain, up.say, up.start = Pipe(EOFError()), types.SimpleNamespace(kill=lambda: started.append('kill')), 0, lines.append, lambda: started.append('start')
        with tempfile.TemporaryDirectory() as d:
            big, small = os.path.join(d, 'big.jpg'), os.path.join(d, 'small.jpg')
            up.write(Image.new('RGB', (8, 6)), big, small)
            self.assertEqual((lines, started, sizes(big, small)), ([], [], [(32, 24), (16, 12)]))

class StoppingForReal(unittest.TestCase):
    def test_a_stop_while_a_new_upscaler_loads_ends_cleanly(self):
        """The whole stop, with a real process: before the hook, the loader's line was printed while Python shut down and aborted
        it (exit 134) in 9 stops of 10."""
        for _ in range(3):
            done = subprocess.run([sys.executable, '-c', STOP, os.path.dirname(os.path.abspath(upscale.__file__))], capture_output=True, text=True, timeout=60, check=False)
            self.assertEqual((done.returncode, done.stdout), (0, 'stopping\n'), done.stderr[-300:])

class Refusals:
    """A stand-in for the Neural Engine's model: it refuses the first `n` askings, then answers with a black frame 4x the size."""
    def __init__(self, n): self.n, self.asked = n, 0
    def predict(self, d):
        import numpy as np
        self.asked += 1
        if self.asked <= self.n: raise RuntimeError(COREML[len('error: '):])
        return {'y': np.zeros((1, 3, d['x'].shape[2]*4, d['x'].shape[3]*4), np.float32)}

class OneFrame:
    """The spring's end of the pipe, as the upscaler's process sees it: one frame to write, then the spring has stopped."""
    def __init__(self, job): self.jobs, self.sent = [job], []
    def send(self, what): self.sent.append(what)
    def recv(self):
        if not self.jobs: raise EOFError
        return self.jobs.pop()

class AskingTwice(unittest.TestCase):
    def test_a_first_answer_is_asked_for_once(self):
        asked = []
        self.assertEqual(upscale.twice(lambda: asked.append(1) or 'frame'), ('frame', None)); self.assertEqual(len(asked), 1)
    def test_a_refusal_is_asked_again_once_and_a_second_refusal_is_raised(self):
        def engine(refusals, asked):
            def ask():
                asked.append(1)
                if len(asked) <= refusals: raise RuntimeError(f'refusal {len(asked)}')
                return 'frame'
            return ask
        asked = []; got, why = upscale.twice(engine(1, asked))
        self.assertEqual((got, why, len(asked)), ('frame', 'RuntimeError: refusal 1', 2))   # words, not the exception: it would hold the request
        for refusals in (2, 3):
            asked = []
            with self.assertRaisesRegex(RuntimeError, 'refusal 2'): upscale.twice(engine(refusals, asked))
            self.assertEqual(len(asked), 2)                               # never a third asking: the answer deadline is the spring's
    @unittest.skipUnless(HAVE_PIL and HAVE_NUMPY, 'needs numpy and Pillow: the upscaler\'s process writes a real JPEG')
    def test_the_upscalers_process_asks_the_engine_twice_before_it_calls_a_frame_failed(self):
        for refusals, answer in ((0, r'^ok$'), (1, r'^ok, asked twice: RuntimeError: \{'), (2, r'^error: RuntimeError: \{')):
            model = Refusals(refusals)
            ct = types.SimpleNamespace(ComputeUnit=types.SimpleNamespace(CPU_AND_NE=0),
                                       models=types.SimpleNamespace(MLModel=lambda package, compute_units, model=model: model))
            real = sys.modules.get('coremltools'), upscale.build
            sys.modules['coremltools'], upscale.build = ct, lambda: None   # no Core ML and no model file: only the process's own loop
            try:
                with tempfile.TemporaryDirectory() as d:
                    big, small = os.path.join(d, 'big.jpg'), os.path.join(d, 'small.jpg')
                    conn = OneFrame((bytes(8*6*3), (8, 6), big, small)); upscale._work(conn)
                    written = sizes(big, small)
            finally:
                upscale.build = real[1]
                if real[0] is None: del sys.modules['coremltools']
                else: sys.modules['coremltools'] = real[0]
            self.assertEqual(conn.sent[0], 'Neural Engine'); self.assertRegex(conn.sent[1], answer)
            self.assertEqual(model.asked, min(refusals + 1, 2))
            self.assertEqual(written, [(32, 24), (16, 12)] if refusals < 2 else [])
    @unittest.skipUnless(HAVE_PIL and HAVE_NUMPY, 'needs numpy and Pillow: the upscaler\'s process writes a real JPEG')
    def test_the_upscalers_process_writes_a_frame_on_the_gpu_when_core_ml_is_missing(self):
        import numpy as np
        def no_core_ml(package, compute_units): raise OSError('no Core ML here')
        ct = types.SimpleNamespace(ComputeUnit=types.SimpleNamespace(CPU_AND_NE=0), models=types.SimpleNamespace(MLModel=no_core_ml))
        torch = types.SimpleNamespace(backends=types.SimpleNamespace(mps=types.SimpleNamespace(is_available=lambda: False)))
        real = {name: sys.modules.get(name) for name in ('coremltools', 'torch')}, upscale.build, upscale.esrgan_gpu
        sys.modules.update(coremltools=ct, torch=torch); upscale.build = lambda: None
        upscale.esrgan_gpu = lambda dev: lambda x: np.zeros((x.shape[0]*4, x.shape[1]*4, 3), np.float32)   # the render's model, standing in
        try:
            with tempfile.TemporaryDirectory() as d:
                big, small = os.path.join(d, 'big.jpg'), os.path.join(d, 'small.jpg')
                conn = OneFrame((bytes(8*6*3), (8, 6), big, small)); upscale._work(conn)
                written = sizes(big, small)
        finally:
            upscale.build, upscale.esrgan_gpu = real[1:]
            for name, module in real[0].items():
                if module is None: del sys.modules[name]
                else: sys.modules[name] = module
        self.assertEqual((conn.sent, written), (['GPU (OSError)', 'ok'], [(32, 24), (16, 12)]))

class T:
    """A stand-in tensor over a numpy array: only what latent.Vae asks of one."""
    def __init__(self, a): self.a = a
    def half(self): return T(self.a.astype('float16'))
    def float(self): return T(self.a.astype('float32'))
    def isfinite(self): return T(np.isfinite(self.a))
    def all(self): return self.a.all()
    def clamp(self, lo, hi): return T(self.a.clip(lo, hi))
    def permute(self, *axes): return T(self.a.transpose(axes))
    def cpu(self): return self
    def numpy(self): return self.a
    def __add__(self, k): return T(self.a + k)
    def __truediv__(self, k): return T(self.a/k)
    def __getitem__(self, i): return T(self.a[i])

class Part:
    """A stand-in for a piece of the decoder: it hands on what it is given and notes how it was asked, and a broken one answers
    NaN once it runs in half precision."""
    def __init__(self, name, asked, broken=False): self.name, self.asked, self.broken = name, asked, broken
    def __deepcopy__(self, memo): return Part(self.name, self.asked, self.broken)   # the note of what was asked is shared with its copy
    def half(self): self.name += ' in half'; return self
    def __call__(self, x):
        self.asked.append(f'{self.name} ({x.a.dtype})')
        return T(np.full_like(x.a, np.nan)) if self.broken and 'half' in self.name else x

def stand_in_vae(asked, broken=False):
    def decode(x): asked.append(f'the whole VAE ({x.a.dtype})'); return types.SimpleNamespace(sample=x)
    return types.SimpleNamespace(config=types.SimpleNamespace(scaling_factor=0.5), decode=decode,
                                 post_quant_conv=Part('way in', asked), decoder=Part('decoder', asked, broken))

@unittest.skipUnless(HAVE_NUMPY, 'needs numpy: a decoded frame is an array')
class TheWayOut(unittest.TestCase):
    Z = 0.25                                            # a latent of 0.25 everywhere: 0.5 out of the decoder, level 191.25
    def decoded(self, **how):
        asked, said = [], []
        V = latent.Vae(stand_in_vae(asked, how.pop('broken', False)), 'cpu', say=said.append, **how)
        return V.dec_array(T(np.full((1, 3, 2, 4), self.Z, 'float32'))), asked, said
    def test_full_precision_unless_asked(self):
        a, asked, said = self.decoded()
        self.assertEqual((a.shape, float(a.min()), float(a.max())), ((2, 4, 3), 191.25, 191.25))
        self.assertEqual((asked, said), (['the whole VAE (float32)'], []))
    def test_fast_is_half_precision_and_the_same_picture(self):
        a, asked, said = self.decoded(fast=True)
        self.assertEqual((float(a.min()), float(a.max()), str(a.dtype)), (191.25, 191.25, 'float32'))
        self.assertEqual((asked, said), (['way in in half (float16)', 'decoder in half (float16)'], []))
    def test_a_frame_that_is_not_finite_is_decoded_again_in_full(self):
        a, asked, said = self.decoded(fast=True, broken=True)
        self.assertEqual((float(a.min()), float(a.max())), (191.25, 191.25))           # never a black frame into the water
        self.assertEqual(asked, ['way in in half (float16)', 'decoder in half (float16)', 'the whole VAE (float32)'])
        self.assertEqual(len(said), 1); self.assertIn('full precision', said[0])

class Words(unittest.TestCase):
    def test_no_prompt_twice(self):
        state = {'i': 0, 'life': 7, 'stride': [774013, 316353]}
        words = spring.prompts(state); seen = {next(words)[0] for _ in range(3000)}
        self.assertEqual(len(seen), 3000); self.assertEqual(state['i'], 3000)
        self.assertEqual(state['N'] % 6, 0)                               # every trio in all six orders

if __name__ == '__main__':
    unittest.main(verbosity=1)
