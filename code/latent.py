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

def decoder_engine(vae, h, w, package=None):
    """The VAE's way out as a Core ML program on the GPU, for latents of one size (h x w): the same decoder and weights, converted
    once (about a minute, kept in code/models/) from the full-precision VAE while it is still on the CPU. Returns z -> the
    decoder's answer, -1..1. Core ML's own GPU path ran it in half the time of the half-precision decoder here, the same
    picture to within 4 levels of 255 (48 frames of a recorded walk, twice, 2026-12-31); its Neural Engine path is faster still
    and moves the picture more, so it is not used."""
    import coremltools as ct
    package = package or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models', f'vae_decoder_sd15_{w}x{h}.mlpackage')
    if not os.path.isdir(package):
        class Out(torch.nn.Module):
            def __init__(self): super().__init__(); self.q, self.d, self.sc = vae.post_quant_conv, vae.decoder, vae.config.scaling_factor
            def forward(self, z): return self.d(self.q(z/self.sc))
        with torch.no_grad(): tr = torch.jit.trace(Out().eval().requires_grad_(False), torch.randn(1, 4, h, w))
        ml = ct.convert(tr, inputs=[ct.TensorType(name='z', shape=(1, 4, h, w))], outputs=[ct.TensorType(name='x')],
                        convert_to='mlprogram', compute_precision=ct.precision.FLOAT16, minimum_deployment_target=ct.target.macOS15)
        os.makedirs(os.path.dirname(os.path.abspath(package)), exist_ok=True); new = package[:-len('.mlpackage')] + '.new.mlpackage'
        ml.save(new); os.replace(new, package)      # a conversion that was cut short leaves no package to load
    m = ct.models.MLModel(package, compute_units=ct.ComputeUnit.CPU_AND_GPU)
    return lambda z: torch.from_numpy(m.predict({'z': z.detach().float().cpu().numpy()})['x'].astype(np.float32))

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
