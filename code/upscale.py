#!/usr/bin/env python3
# Real-ESRGAN x4: a graded 640 x 480 frame becomes 2560 x 1920, as the final loop was made (loop_render.py), from
# code/models/RealESRGAN_x4plus.pth. The spring runs it in a process of its own on the Mac's Neural Engine (Core ML), so the
# GPU keeps dreaming; the render runs it on the GPU (esrgan_gpu).
#   python3 code/upscale.py        build the Neural Engine copy of the model once (code/models/, outside git; ~20 s)
import atexit, multiprocessing.util, os, threading, time   # multiprocessing before stop() is registered: at exit the last registered runs first
HERE = os.path.dirname(os.path.abspath(__file__))
WEIGHTS = os.path.join(HERE, 'models', 'RealESRGAN_x4plus.pth')
PACKAGE = os.path.join(HERE, 'models', 'RealESRGAN_x4plus_640x480.mlpackage')
W, H = 640, 480
TWICE = 'ok, asked twice: '      # how the upscaler's process opens its answer when the engine refused a frame once and then wrote it
stopping = []                   # not empty once the spring is stopping: stop() fills it
acting = threading.Lock()       # held from a look at `stopping` to the end of what it allows (a log line, a new process), and by stop() as it marks
STOP_S = 3.5                    # the longest stop() waits for either: the tunnel is closed after it, and launchd kills the spring 5 s after asking
LOAD_S = 180                    # the longest a new upscaler may take to load its model and say hello (17 to 46 s measured on a busy Mac)

def stop():
    """Marks the stop. Run at exit, before multiprocessing ends the upscaler's process, so a thread that then hears from its pipe
    says nothing: a line printed while Python shuts down can abort it. It waits for what a thread is in the middle of: a log line
    is out before the mark, or not said; a new upscaler is started before it, where multiprocessing ends it with the rest, or not
    at all (one started later would load its model with no spring left to use it)."""
    held = acting.acquire(timeout=STOP_S); stopping.append(True)
    if held: acting.release()
atexit.register(stop)

def esrgan_gpu(dev):
    """The model on the GPU in fp16: HxWx3 float 0..255 in, 4x the size out (the render's own path)."""
    import torch
    from spandrel import ModelLoader
    net = ModelLoader().load_from_file(WEIGHTS).to(dev).eval(); net.model.half()
    @torch.no_grad()
    def run(x):
        t = torch.from_numpy(x/255).permute(2, 0, 1).unsqueeze(0).to(dev, torch.float16)
        return net(t)[0].float().clamp(0, 1).permute(1, 2, 0).cpu().numpy()*255
    return run

def build():
    """Convert the model for Core ML at the spring's frame size. Traced small with gradients off (a full-size trace keeps every
    activation and runs out of memory); the network is all convolutions, so the size is set at conversion."""
    import torch, coremltools as ct
    from spandrel import ModelLoader
    net = ModelLoader().load_from_file(WEIGHTS).model.eval().float()
    with torch.no_grad(): tr = torch.jit.trace(net, torch.rand(1, 3, 64, 64))
    ml = ct.convert(tr, inputs=[ct.TensorType(name='x', shape=(1, 3, H, W))], outputs=[ct.TensorType(name='y')],
                    convert_to='mlprogram', compute_precision=ct.precision.FLOAT16, minimum_deployment_target=ct.target.macOS15)
    ml.save(PACKAGE)

def twice(ask):
    """ask()'s answer, and the first refusal in words if it had to be asked a second time (else None). The Neural Engine's
    driver can lose a request's input when the engine has just woken from an idle power-off (the kernel says 'No input resource in
    the buffer cache'); the request after it finds the engine awake. A second refusal is raised, as a first one was before."""
    try: return ask(), None
    except Exception as e: why = f'{e.__class__.__name__}: {e}'   # any refusal: the log holds Core ML's words for it, not its type. Kept
    return ask(), why                                             # as words: the exception itself would keep the refused request's arrays

def _work(conn):
    """The upscaler's own process: Core ML holds Python's lock while it runs, so it cannot share one with the dreaming."""
    import numpy as np
    from PIL import Image
    try:
        import coremltools as ct
        if not os.path.exists(PACKAGE): build()
        m = ct.models.MLModel(PACKAGE, compute_units=ct.ComputeUnit.CPU_AND_NE); how = 'Neural Engine'
        def run(im):
            x = {'x': (np.asarray(im, np.float32)/255).transpose(2, 0, 1)[None]}
            y, again = twice(lambda: m.predict(x))
            return np.clip(y['y'][0].transpose(1, 2, 0), 0, 1)*255, again
    except Exception as e:                          # no Core ML: the GPU, slower, sharing time with the dreams
        import torch
        gpu = esrgan_gpu('mps' if torch.backends.mps.is_available() else 'cpu'); how = f'GPU ({e.__class__.__name__})'
        def run(im): return gpu(np.asarray(im, np.float32)), None
    conn.send(how)
    while True:
        try: data, size, big, small = conn.recv()
        except (EOFError, OSError): return          # the spring has stopped
        try:
            y, again = run(Image.frombytes('RGB', size, data))
            out = Image.fromarray(y.round().astype(np.uint8)); del y    # 59 MB of floats, not held while waiting for the next frame
            out.save(big, quality=86); out.resize((out.width//2, out.height//2), Image.LANCZOS).save(small, quality=86)
            conn.send('ok' if again is None else TWICE + again)
        except Exception as e: conn.send(f'error: {e.__class__.__name__}: {e}')

def one_line(why):
    """A reason as one log line. Core ML's error spans several lines, then repeats itself inside UserInfo={...}: the first telling is kept."""
    return ' '.join(str(why).split()).split(' UserInfo=')[0]

class Upscaler:
    """write(im, big, small): the 4K frame and its 1280 x 960 copy for small screens. The upscaler's process asks the engine twice
    before it calls a frame failed (twice). The water never waits for the upscaler: when it fails, that frame is enlarged plainly
    and a new upscaler is started, whose model loads beside the pour; frames are enlarged plainly until it says hello. One upscaler
    process at a time: a new one is started only once the last has been killed."""
    def __init__(self, say=lambda *a: print(*a, flush=True)):   # say: how its lines reach the log (the spring's puts the time on each)
        self.say, self.frames, self.took, self.plain = say, 0, 0., 0   # frames upscaled, the seconds the last 500 took; frames enlarged plainly since
        self.start()
        if self.loading.ident: self.loading.join()  # the first load is waited for: the water opens on an upscaled frame
    def tell(self, line):
        """A line for the log, unless the spring is stopping (stopping, above)."""
        with acting:
            if not stopping: self.say(line)
    def start(self):
        """A new upscaler process, started and waited for on a thread of its own, so the pour that called is not held."""
        self.conn, self.began = None, time.monotonic()   # no upscaler to hand a frame to until this one says hello
        self.loading = threading.Thread(target=self.load, daemon=True)
        try: self.loading.start()
        except RuntimeError as e: self.tell(f'upscale: no thread for the new upscaler ({e}); frames are enlarged plainly until the next try')
    def load(self):
        proc = how = None
        try:
            with acting:                            # see stop(): before the stop is marked, or not at all
                if stopping: return
                ctx = multiprocessing.get_context('spawn'); conn, child = ctx.Pipe()
                proc = ctx.Process(target=_work, args=(child,), daemon=True); proc.start()
            child.close()                           # its end is the child's alone now: if the child dies, the pipe says so at once
            if conn.poll(LOAD_S): how = conn.recv()
        except (EOFError, OSError) as e: self.tell(f'upscale: {e.__class__.__name__} from the new upscaler')   # not started, or died loading
        if how is None:
            if proc and proc.is_alive(): proc.kill()     # a late hello would be read as a frame's answer
            return self.tell('upscale: the new upscaler did not start; frames are enlarged plainly until the next one does')
        self.proc, self.conn = proc, conn; self.tell(f'upscale: Real-ESRGAN x4 on the {how}')
    def waiting(self):
        """True while there is no upscaler to hand a frame to: a new one is loading, or did not start. One that did not start is
        tried again a load's deadline after it began, not at every frame: each try loads the model anew."""
        if self.conn is not None: return False
        if not self.loading.is_alive() and self.conn is None and time.monotonic() - self.began > LOAD_S: self.start()   # conn read again: the
        return self.conn is None                                                                                   # hello may have just come
    def enlarge(self, im, big, small):
        from PIL import Image
        out = im.resize((im.width*4, im.height*4), Image.LANCZOS); out.save(big, quality=86)
        out.resize((im.width*2, im.height*2), Image.LANCZOS).save(small, quality=86); self.plain += 1
    def write(self, im, big, small):
        im = im.convert('RGB'); t0 = time.time()
        if self.waiting(): return self.enlarge(im, big, small)
        conn = self.conn
        try:
            conn.send((im.tobytes(), im.size, big, small))
            why = conn.recv() if conn.poll(20) else 'no answer in 20 s'
        except Exception as e: why = f'{e.__class__.__name__}: {e}'   # the pipe to an upscaler that has died
        if why == 'ok' or why.startswith(TWICE): return self.upscaled(why, t0)
        if stopping: return self.enlarge(im, big, small)   # the spring ended this upscaler itself: no new one. The exit may cut the plain
                                                           # write short; the pour publishes a frame only after this returns
        self.tell(f'upscale: failed ({one_line(why)}); this frame enlarged plainly, a new upscaler loads beside the water')
        try: self.proc.kill(); conn.close()
        except Exception: pass
        self.start(); self.enlarge(im, big, small)  # the new one first: a plain frame that cannot be written leaves no closed pipe in use
    def upscaled(self, why, t0):
        """The count and the log lines of a frame the upscaler wrote."""
        if why != 'ok': self.tell(f'upscale: the engine refused a frame once ({one_line(why[len(TWICE):])}); asked again, it wrote it')
        if self.plain: self.tell(f'upscale: back, after {self.plain} frames enlarged plainly'); self.plain = 0
        self.frames += 1; self.took += time.time() - t0
        if self.frames % 500 == 0: self.tell(f'upscale: {self.took/500:.2f}s a frame over the last 500'); self.took = 0.

if __name__ == '__main__':
    t0 = time.time(); build(); print(f'built {PACKAGE} in {time.time() - t0:.0f}s')
