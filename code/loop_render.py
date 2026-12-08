#!/usr/bin/env python3
"""
loop_render — final render, MAX QUALITY.

Reuses the cached 32 dreamed anchors (no re-dream), Catmull-decodes the slow
loop (M=190 -> 6080 frames, ~8:30), and runs Real-ESRGAN 4x on every frame for
a native 2560x1920 output (vs lanczos upscale).

Grade order is split so the "clean + dirty" texture survives super-res:
    colour grade @640  ->  ESRGAN 4x  ->  grain + vignette @2560
"""
import os, sys, time, subprocess, torch, numpy as np
from diffusers import AutoencoderKL
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from latent import catmull                       # shared with the spring
from upscale import esrgan_gpu                   # Real-ESRGAN x4, fp16 on the GPU
from harmonize import grade_color, vignette, grain   # the palette lock, one home for every script

HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE)
CACHE=os.path.join(HERE,"anchors_final.pt")
OUT=os.path.join(ROOT,"video","veritas_loop_v45_"+( "4k" if len(sys.argv)<=2 else sys.argv[2])+".mp4")
PROG=os.path.splitext(OUT)[0]+".progress"        # how far, and the time left, beside the video
os.makedirs(os.path.dirname(OUT),exist_ok=True)  # video/ is local only: a fresh clone has none
MODEL="stable-diffusion-v1-5/stable-diffusion-v1-5"
device="mps"
M=int(sys.argv[1]) if len(sys.argv)>1 else 190     # frames/gap (M=19 -> 10% preview)
FPS=12; DEC_BATCH=4
W,H=640,480; OW,OH=W*4,H*4            # 2560 x 1920

# the finish at full size, after the upscale, so the grain stays fine (precomputed once)
VIG, GRAIN_HI = vignette(OW, OH), grain(OW, OH)
def grade_finish(x):                   # x: OHxOWx3 float 0..255
    return np.clip(x*VIG+GRAIN_HI,0,255).astype(np.uint8)

print("loading VAE + Real-ESRGAN…")
vae=AutoencoderKL.from_pretrained(MODEL,subfolder="vae",torch_dtype=torch.float32).to(device)
vae.enable_slicing(); SCALE=vae.config.scaling_factor
esrgan=esrgan_gpu(device)              # HxWx3 float 0..255 -> OHxOWx3 float 0..255 (fp16: 2x faster, fits memory)

@torch.no_grad()
def decode_batch(lats):                # list of [1,4,h,w] -> list of HxWx3 float 0..255
    t=torch.cat(lats,0)
    im=((vae.decode(t/SCALE).sample.clamp(-1,1)+1)/2)
    return [(im[i].permute(1,2,0).cpu().numpy()*255) for i in range(im.shape[0])]


anchors=[a.to(device) for a in torch.load(CACHE)]; K=len(anchors)
total=K*M
print(f"{K} anchors x {M} = {total} frames -> {total/FPS:.0f}s @ {FPS}fps -> {OW}x{OH}")

ff=__import__("imageio_ffmpeg").get_ffmpeg_exe()
proc=subprocess.Popen([ff,"-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{OW}x{OH}",
    "-framerate",str(FPS),"-i","-","-c:v","libx264","-profile:v","high","-pix_fmt","yuv420p",
    "-crf","15","-movflags","+faststart",OUT],stdin=subprocess.PIPE)

# build ordered (anchor, u) spec list
specs=[]
for i in range(K):
    for j in range(M): specs.append((i,j))

t0=time.time(); idx=0
for b0 in range(0,len(specs),DEC_BATCH):
    batch=specs[b0:b0+DEC_BATCH]
    lats=[]
    for (i,j) in batch:
        p0,p1,p2,p3=anchors[(i-1)%K],anchors[i],anchors[(i+1)%K],anchors[(i+2)%K]
        lats.append(catmull(j/M,p0,p1,p2,p3))
    decoded=decode_batch(lats)
    torch.mps.empty_cache()
    for frame640 in decoded:
        col=grade_color(frame640)
        hi=esrgan(col)
        out=grade_finish(hi)
        proc.stdin.write(out.tobytes())
        torch.mps.empty_cache()
        idx+=1
        if idx%20==0:
            el=time.time()-t0; spf=el/idx; eta=spf*(total-idx)
            line=f"{idx}/{total}  {spf:.1f}s/f  eta {eta/3600:.1f}h"
            print("  "+line,flush=True); open(PROG,"w").write(line+"\n")
proc.stdin.close(); proc.wait()
print(f"\nwrote {OUT}  in {(time.time()-t0)/3600:.1f}h")
