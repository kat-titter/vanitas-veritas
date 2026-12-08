#!/usr/bin/env python3
# The grade, in one home: the palette lock every picture of the piece wears. Luminance becomes a cool monochrome, and a gold-orange
# comes back only where the source was warm (red above blue); then a contrast S-curve and deep blacks.
#   harmonize(img)    the spring's grade (sink.py), on every frame it pours; the eight stills were graded with it too
#   grade_color(x)    the 2026 loop's grade (loop_dream.py, loop_render.py): a faint softness and a wet sheen first, then the lock
#   vignette, grain   the loop's finish, at the size it is applied (640 x 480 in loop_dream, 2560 x 1920 after Real-ESRGAN in loop_render)
import numpy as np
from PIL import Image

COOL = (0.93, 0.98, 1.09)        # the cool, slightly blue tint of the monochrome base
GOLD_TONE = (1.22, 0.80, 0.30)   # the gold-orange of the warm accents
WARM_SCALE = 40.0                # red minus blue above this in the source: the full gold accent
CONTRAST = 1.30                  # S-curve steepness (above 1: more contrast)
BLACK_GAMMA = 1.18               # deepens the blacks
GAIN = 1.05
SOFT_W, GLOSS_W = 0.10, 0.55     # the loop's faint dream softness, and the bloom on its brightest highlights (a wet sheen)

def _warmth(x):                  # where the source is warm: the gold mask, 0..1
    return np.clip((x[..., 0:1] - x[..., 2:3])/WARM_SCALE, 0, 1)

def _lock(x, warm):              # cool monochrome base, gold only where the source was warm
    lum = 0.299*x[..., 0:1] + 0.587*x[..., 1:2] + 0.114*x[..., 2:3]
    return (1 - warm)*(lum*np.array(COOL)) + warm*(lum*np.array(GOLD_TONE))

def _s_curve(n):                 # n in 0..1
    return 1/(1 + np.exp(-CONTRAST*4*(n - 0.5)))

def harmonize(img):
    """A picture in, the same picture graded: the lock, the S-curve, then deep blacks."""
    x = np.asarray(img.convert('RGB'), np.float32)
    n = _s_curve(np.clip(_lock(x, _warmth(x))/255, 0, 1))**BLACK_GAMMA*GAIN
    return Image.fromarray((np.clip(n, 0, 1).astype(np.float32)*255).astype(np.uint8))

def grade_color(x):
    """HxWx3 float 0..255 in and out: softness and sheen, deep blacks, then the lock and the S-curve (the loop's order)."""
    from scipy.ndimage import gaussian_filter              # the loop scripts have scipy; the spring needs only harmonize
    warm = _warmth(x)                                       # read from the source, before the grade moves the colours
    x = (1 - SOFT_W)*x + SOFT_W*gaussian_filter(x, (2.2, 2.2, 0))
    bloom = GLOSS_W*gaussian_filter(np.clip(x - 205, 0, None), (6, 6, 0))   # only the bright speculars bloom
    x = 255 - (255 - x)*(255 - bloom)/255
    x = np.clip(np.clip(x/255, 0, 1)**BLACK_GAMMA*GAIN, 0, 1)*255
    return (_s_curve(np.clip(_lock(x, warm)/255, 0, 1))*255).astype(np.float32)

def vignette(w, h, strength=0.28):
    """A grime vignette: 1 in the middle, darker toward the corners, as an HxWx1 multiplier."""
    yy, xx = np.mgrid[0:h, 0:w]; r = np.sqrt(((xx - w/2)/(w/2))**2 + ((yy - h/2)/(h/2))**2)
    return (1 - strength*np.clip(r - 0.55, 0, None)/0.65)[..., None]

def grain(w, h, amount=4.0):
    """A fixed fine grain (the same every frame), HxWx3."""
    return np.random.default_rng(0).normal(0, amount, (h, w, 3))
