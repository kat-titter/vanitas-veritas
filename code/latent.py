#!/usr/bin/env python3
# The latent toolkit the dream scripts share: the curves a walk follows through Stable Diffusion's latent space, and the VAE's
# way in and out. Used by spring.py (the live water) and by loop_dream.py and loop_render.py (the loop's render).
import os

import numpy as np, torch
from PIL import Image

def slerp(t, a, b, eps=1e-6):
    """Along the great circle from a to b; a straight line when the two point the same way."""
    af, bf = a.flatten(), b.flatten()
    om = torch.acos(torch.clamp(torch.dot(af/af.norm(), bf/bf.norm()), -1 + eps, 1 - eps)); so = torch.sin(om)
    if so.abs() < eps: return (1 - t)*a + t*b
    return (torch.sin((1 - t)*om)/so)*a + (torch.sin(t*om)/so)*b

def catmull(u, p0, p1, p2, p3):
    """Catmull-Rom: through p1 at u=0 and p2 at u=1, leaving each knot the way it arrived."""
    u2, u3 = u*u, u*u*u
    return 0.5*((2*p1) + (-p0 + p2)*u + (2*p0 - 5*p1 + 4*p2 - p3)*u2 + (-p0 + 3*p1 - 3*p2 + p3)*u3)

LOAD_S = 120                    # the longest the decoder's process may take to load its model and say hello
DECODE_S = 10                   # and to answer one latent (0.5 to 0.7 s measured, the slower on a Mac at load 88)

def decoder_package(vae, h, w, package=None):
    """The VAE's way out as a Core ML program for latents of one size (h x w): the same decoder and weights, converted once
    (about a minute, kept in code/models/) from the full-precision VAE while it is still on the CPU. Returns the package's path."""
    package = package or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models', f'vae_decoder_sd15_{w}x{h}.mlpackage')
    if os.path.isdir(package): return package
    import coremltools as ct
    class Out(torch.nn.Module):
        def __init__(self): super().__init__(); self.q, self.d, self.sc = vae.post_quant_conv, vae.decoder, vae.config.scaling_factor
        def forward(self, z): return self.d(self.q(z/self.sc))
    with torch.no_grad(): tr = torch.jit.trace(Out().eval().requires_grad_(False), torch.randn(1, 4, h, w))
    ml = ct.convert(tr, inputs=[ct.TensorType(name='z', shape=(1, 4, h, w))], outputs=[ct.TensorType(name='x')],
                    convert_to='mlprogram', compute_precision=ct.precision.FLOAT16, minimum_deployment_target=ct.target.macOS15)
    os.makedirs(os.path.dirname(os.path.abspath(package)), exist_ok=True); new = package[:-len('.mlpackage')] + '.new.mlpackage'
    ml.save(new); os.replace(new, package)          # a conversion that was cut short leaves no package to load
    return package

def _decode(conn, package, shape):
    """The decoder's own process: Core ML holds Python's lock for the whole of a decode (a thread beside one stood still for up
    to 1.3 s, 2027-01-01), so it cannot share one with the pour, the basin's server and the tunnel watch. It only loads the
    package; a latent comes in as float32 bytes and the decoder's answer goes back the same way. A decode Core ML refuses ends
    this process with Core ML's words in the log, and the spring reads that as a decoder that has died."""
    import coremltools as ct
    m = ct.models.MLModel(package, compute_units=ct.ComputeUnit.CPU_AND_GPU)
    def run(z):                                     # a copy: Core ML refuses an array it may not write to, as one over bytes is
        return m.predict({'z': np.frombuffer(z, np.float32).reshape(shape).copy()})['x'].astype(np.float32, copy=False).tobytes()
    run(bytes(4*int(np.prod(shape))))               # the first decode readies the GPU's program: the hello means a decode is fast
    conn.send_bytes(b'hello')
    while True:
        try: z = conn.recv_bytes()
        except (EOFError, OSError): return          # the spring has stopped
        conn.send_bytes(run(z))

def decoder_engine(vae, h, w, package=None):
    """The way out through Core ML's own GPU path, in a process of its own (_decode): half the time of the half-precision decoder
    here, the same picture to within 4 levels of 255 (48 frames of a recorded walk, twice, 2026-12-31); its Neural Engine path
    is faster still and moves the picture more, so it is not used. Returns z -> the decoder's answer, -1..1, once the process
    has said hello. A process that dies, or is silent past its deadline, is killed and the asking raises; it is not started
    again: what decodes instead (Vae) is the same picture about half a second a frame slower, where a new process would cost a
    thread and a waiting state for a failure not yet seen once, and the next start of the spring brings it back."""
    import multiprocessing as mp
    package = decoder_package(vae, h, w, package)
    ctx = mp.get_context('spawn'); conn, child = ctx.Pipe()
    proc = ctx.Process(target=_decode, args=(child, package, (1, 4, h, w)), daemon=True); proc.start()
    child.close()                                   # its end is the child's alone now: if the child dies, the pipe says so at once
    def answer(within):
        try:
            if conn.poll(within): return conn.recv_bytes()
            why = f"no answer from the decoder's process in {within} s"
        except (EOFError, OSError): why = "the decoder's process has died"
        proc.kill(); conn.close()                   # a late answer would be read as the next frame's
        raise OSError(why)
    answer(LOAD_S)
    def engine(z):
        try: conn.send_bytes(z.float().cpu().numpy().tobytes())
        except OSError: pass                        # a closed or broken pipe: answer() says which and cleans up
        return torch.from_numpy(np.frombuffer(answer(DECODE_S), np.float32).reshape(1, 3, h*8, w*8).copy())
    return engine

class Vae:
    """The VAE's way in (a picture already at the working size) and out (a picture). With fast, the way out runs in half
    precision on a copy of the decoder: the same picture to within 4 levels of 255, in about 0.7 of the time (48 frames of a
    recorded walk, 2026-12-31). A decode that does not come out finite is made again in full precision, and say() is told.
    With an engine (decoder_engine), the way out is asked of it first; one that fails is not asked again."""
    def __init__(self, vae, dev, fast=False, say=None, engine=None):
        self.vae, self.dev, self.sc, self.say, self.half, self.engine = vae, dev, vae.config.scaling_factor, say, None, engine
        if fast:
            import copy
            q, d = copy.deepcopy(vae.post_quant_conv).half(), copy.deepcopy(vae.decoder).half()
            self.half = lambda z: d(q((z/self.sc).half())).float()
    @torch.no_grad()
    def enc(self, im):
        a = torch.from_numpy(np.asarray(im.convert('RGB'), np.float32)/127.5 - 1)
        return self.vae.encode(a.permute(2, 0, 1).unsqueeze(0).to(self.dev)).latent_dist.mean*self.sc
    @torch.no_grad()
    def out(self, z):
        """The decoder's answer, -1..1: the engine's when there is one, else the fast way; an answer that is not finite is made
        again the next way down, ending in full precision."""
        if self.engine is not None:
            try:
                x = self.engine(z)
                if bool(x.isfinite().all()): return x
                if self.say: self.say('decode: the engine did not come out finite; this frame is decoded on the GPU')
            except Exception as e:
                self.engine = None
                if self.say: self.say(f'decode: the engine failed ({type(e).__name__}: {str(e)[:80]}); from here the GPU decodes')
        if self.half is not None:
            x = self.half(z)
            if bool(x.isfinite().all()): return x
            if self.say: self.say('decode: half precision did not come out finite; this frame is decoded in full precision')
        return self.vae.decode(z/self.sc).sample
    def dec_array(self, z):                         # HxWx3 float 0..255
        return ((self.out(z).clamp(-1, 1) + 1)/2)[0].permute(1, 2, 0).cpu().numpy()*255
    def dec(self, z):
        return Image.fromarray(self.dec_array(z).round().astype(np.uint8))
