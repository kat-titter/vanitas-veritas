#!/usr/bin/env python3
"""Score runs of the basin recorder.   python3 score.py <run> [<run> ...]   (HF_HUB_OFFLINE=1; CLIP ViT-B/32 from the local cache)
Per captured second, three measures, each against the frame the spring was pouring at that moment (the same crop the window shows):
  reads     CLIP picks a thing (skull / flower / soap bubble / face) over 'abstract fluid, no object'      -> % of seconds
  same      CLIP picks the same thing in the basin as in the frame poured                                   -> % of seconds
  like      Pearson r of luminance, basin vs frame, at 96 px wide (1 = the frame itself; lag, smear and bubbles lower it)
  crisp     fine detail kept: energy of the 2-8 px band in the basin over the same in the frame (the dots)
Writes runs/<run>/scores.json; prints one line per run. Needs numpy, pillow, torch and transformers (about 1.5 GB while it runs)."""
import json, os, sys
import numpy as np
from PIL import Image, ImageFilter
from serve import FEED, RUNS
LABELS = ['a skull', 'a flower', 'a soap bubble or glass sphere', 'a human face', 'abstract fluid, no object']; NOTHING = len(LABELS) - 1
_clip = None
def clip_probs(ims, bs=32):
    global _clip
    import torch
    if _clip is None:
        from transformers import CLIPModel, CLIPProcessor
        _clip = (CLIPModel.from_pretrained('openai/clip-vit-base-patch32').eval(), CLIPProcessor.from_pretrained('openai/clip-vit-base-patch32'))
    model, proc = _clip; out = []
    with torch.no_grad():
        for i in range(0, len(ims), bs):
            x = proc(text=[f'a photograph of {l}' for l in LABELS], images=ims[i:i + bs], return_tensors='pt', padding=True)
            out += model(**x).logits_per_image.softmax(-1).tolist()
    return out
def crop_like_window(im, w, h):                      # the part of a 4:3 frame the web page shows in a w x h window (verse/sync.html layout(): fill)
    bw = 1.02*max(w, h*4/3); bh = bw*3/4; fx, fy = w/bw, h/bh
    W, H = im.size; return im.crop((round(W*(1 - fx)/2), round(H*(1 - fy)/2), round(W*(1 + fx)/2), round(H*(1 + fy)/2)))
def lum(im, size): return np.asarray(im.convert('L').resize(size, Image.LANCZOS), dtype=np.float32)/255
def band(im, size=(400, 300)):                       # energy between a 2 px and an 8 px blur: dots and fine edges
    g = im.convert('L').resize(size, Image.LANCZOS)
    a = np.asarray(g.filter(ImageFilter.GaussianBlur(1)), dtype=np.float32); b = np.asarray(g.filter(ImageFilter.GaussianBlur(4)), dtype=np.float32)
    return float(((a - b)**2).mean())
def score(run):
    d = os.path.join(RUNS, run); m = json.load(open(os.path.join(d, 'meta.json'))); rows = m['rows']
    caps = [Image.open(os.path.join(d, f"c{r['n']:04d}.jpg")).convert('RGB') for r in rows]
    srcs = {s: crop_like_window(Image.open(os.path.join(FEED, f'f{s:03d}.jpg')).convert('RGB'), m['w'], m['h']) for s in sorted({r['seq'] for r in rows if r['seq'] is not None})}
    pc = clip_probs(caps); ps = dict(zip(srcs, clip_probs(list(srcs.values()))))
    out = []
    for r, im, p in zip(rows, caps, pc):
        s = r['seq']; src = srcs[s]; q = ps[s]; a, b = lum(im, (96, 64)), lum(src, (96, 64))
        like = float(np.corrcoef(a.ravel(), b.ravel())[0, 1]) if a.std() > 1e-4 else 0.0
        out.append({'n': r['n'], 't': r['t'], 'seq': s, 'kind': r['kind'], 'top': int(np.argmax(p)), 'p': [round(x, 3) for x in p], 'raw_top': int(np.argmax(q)),
                    'like': round(like, 3), 'crisp': round(band(im)/max(band(src), 1e-6), 3)})
    live = [o for o in out if o['t'] >= 15]           # the first seconds are the basin filling
    S = {'run': run, 'n': len(live), 'reads': 100*np.mean([o['top'] != NOTHING for o in live]), 'raw_reads': 100*np.mean([o['raw_top'] != NOTHING for o in live]),
         'same': 100*np.mean([o['top'] == o['raw_top'] and o['top'] != NOTHING for o in live]), 'like': float(np.mean([o['like'] for o in live])), 'crisp': float(np.mean([o['crisp'] for o in live])),
         'p_thing': float(np.mean([1 - o['p'][NOTHING] for o in live])), 'raw_p_thing': float(np.mean([1 - ps[o['seq']][NOTHING] for o in live]))}
    json.dump({'summary': S, 'labels': LABELS, 'rows': out, 'url': m['url']}, open(os.path.join(d, 'scores.json'), 'w'))
    print(f"{run:22} n={S['n']:3}  reads {S['reads']:5.1f}%  (frames poured {S['raw_reads']:5.1f}%)  same thing {S['same']:5.1f}%  p(thing) {S['p_thing']:.2f} (raw {S['raw_p_thing']:.2f})  like {S['like']:.2f}  crisp {S['crisp']:.2f}", flush=True)
    return S
if __name__ == '__main__':
    for r in sys.argv[1:]: score(r)
