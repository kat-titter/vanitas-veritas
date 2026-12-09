#!/usr/bin/env python3
"""
loop_dream — "Dreamed Anchors + Smooth Drift"

Decouple LOOK from MOTION:
  * Dream a sparse ring of ANCHOR latents around the loop. At source positions
    the anchor is lightly dreamed (discernible); between sources it is dreamed
    hard (gooey / abstract / weird).  -> "sometimes discernible" rhythm.
  * Between anchors DON'T re-dream — Catmull-spline the latents and just decode.
    Decoding is deterministic => glassy-smooth, flicker-free, cheap, so we can
    pack many slow frames between anchors => slow & meditative.
  * No pixel warps (the waviness is gone). Light haze only.

Anchors are cached (anchors_v3.pt) so length / haze can be retuned without
re-dreaming.  Run with --fresh to re-dream.
"""
import os, sys, glob, math, subprocess, torch, numpy as np
from PIL import Image
from diffusers import StableDiffusionImg2ImgPipeline, LCMScheduler

HERE  = os.path.dirname(os.path.abspath(__file__))
ROOT  = os.path.dirname(HERE)                       # project root (this script lives in code/)
SRC   = os.path.join(ROOT, "source", "veritas")     # 8 source frames
MODEL = "stable-diffusion-v1-5/stable-diffusion-v1-5"
LCM   = "latent-consistency/lcm-lora-sdv1-5"
CACHE = os.path.join(HERE, "anchors_final.pt")      # cached anchors live alongside the script
W, H, INFER, GUID, device = 640, 480, 8, 1.5, "mps"

# ---- v4.4 FINAL: 8 frames, hybrid order, 3x slower, harmonized grade ----
ORDER      = [0,1,4,3,2,7,6,5]   # loop order (sorted-index sequence); None = sorted
D          = 4      # denser dreamed waypoints -> more unique / wandering
M          = 190    # decode frames per anchor gap  (3x slower -> ~8:30 loop)
LOW_STR    = 0.42   # re-dream strength AT source positions
HIGH_STR   = 0.70   # re-dream strength BETWEEN sources (weirder / more unique)
SEED       = 7
FPS        = 12
OUT        = os.path.join(ROOT, "video", "veritas_loop_v45_slow.mp4")
os.makedirs(os.path.dirname(OUT), exist_ok=True)   # video/ is local only: a fresh clone has none

# liquid, gooey, luxe, clean+dirty, swelling-bubble — NOT hazy
PROMPT = ("vanitas, a face and skull slowly melting into a single swelling "
          "iridescent soap bubble, taut glossy surface tension about to burst, "
          "molten viscous liquid wax and pearl oozing, wet glossy reflections, "
          "clustered droplets and spheres, opulent luxurious gilded, deep black "
          "background, jewel-like, clean elegant forms with grimy organic texture, "
          "oneiric weird surreal, dark baroque, luminous monochrome with rich gold")
NEG = ("text, watermark, signature, frame, border, grid, hazy, foggy, blurry, "
       "washed out, milky, low contrast, flat, sculpture, marble statue, ocean, "
       "sea, waves, water ripples, puddle")


fresh = "--fresh" in sys.argv

sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from latent import slerp, catmull, Vae           # shared with the spring (identical to the functions this render was made with)
from harmonize import grade_color, vignette, grain   # the palette lock, one home for every script

VIGNETTE, GRAIN = vignette(W, H), grain(W, H)    # the finish, at 640 x 480 here (loop_render applies it after the upscale)
def grade(img):
    return np.clip(grade_color(img.astype(np.float32))*VIGNETTE + GRAIN, 0, 255).astype(np.uint8)

print("loading pipe…")
pipe=StableDiffusionImg2ImgPipeline.from_pretrained(MODEL,torch_dtype=torch.float32,
        safety_checker=None,requires_safety_checker=False)
pipe.scheduler=LCMScheduler.from_config(pipe.scheduler.config)
pipe.load_lora_weights(LCM, weight_name='pytorch_lora_weights.safetensors'); pipe.fuse_lora(); pipe=pipe.to(device)   # the file named, so it loads offline too
pipe.set_progress_bar_config(disable=True)
pipe.enable_attention_slicing(); pipe.vae.enable_slicing()
vae,SCALE=pipe.vae,pipe.vae.config.scaling_factor

V=Vae(vae,device); dec=V.dec
def enc_img(im): return V.enc(im.convert("RGB").resize((W,H),Image.LANCZOS))   # stretched to 4:3, as this render did

srcs=sorted(glob.glob(os.path.join(SRC,"*.png")))
if ORDER:  srcs=[srcs[i] for i in ORDER]       # apply chosen loop order
print("loop order:", [os.path.basename(p)[:36] for p in srcs])
src_lat=[enc_img(Image.open(p)) for p in srcs]
Nsrc=len(src_lat)

# ---------- build / load dreamed anchor ring ----------
if (not fresh) and os.path.exists(CACHE):
    anchors=[a.to(device) for a in torch.load(CACHE)]
    print(f"loaded {len(anchors)} cached anchors")
else:
    print(f"dreaming {Nsrc*D} anchors…")
    anchors=[]
    for p in range(Nsrc):
        a,b=src_lat[p],src_lat[(p+1)%Nsrc]
        for d in range(D):
            f=d/D
            base=dec(slerp(f,a,b))                       # smooth latent blend
            strength=LOW_STR+(HIGH_STR-LOW_STR)*math.sin(math.pi*f)  # low@source, high@mid
            g=torch.Generator(device=device).manual_seed(SEED)
            dream=pipe(prompt=PROMPT,negative_prompt=NEG,image=base,strength=float(strength),
                       num_inference_steps=INFER,guidance_scale=GUID,generator=g).images[0]
            if device=="mps": torch.mps.empty_cache()
            anchors.append(enc_img(dream))
            print(f"  anchor {len(anchors)}/{Nsrc*D}  (seg {p}, f={f:.2f}, str={strength:.2f})",flush=True)
    torch.save([a.cpu() for a in anchors],CACHE)
    anchors=[a.to(device) for a in anchors]

# ---------- smooth Catmull decode between anchors (no flicker) ----------
K=len(anchors); total=K*M
print(f"decoding {total} frames ({K} anchors x {M}) -> {total/FPS:.1f}s @ {FPS}fps")
ff=__import__("imageio_ffmpeg").get_ffmpeg_exe()
proc=subprocess.Popen([ff,"-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}",
    "-framerate",str(FPS),"-i","-","-vf","scale=1920:1440:flags=lanczos","-c:v","libx264",
    "-profile:v","main","-pix_fmt","yuv420p","-crf","16","-movflags","+faststart",OUT],stdin=subprocess.PIPE)
idx=0
for i in range(K):
    p0,p1,p2,p3=anchors[(i-1)%K],anchors[i],anchors[(i+1)%K],anchors[(i+2)%K]
    for j in range(M):
        u=j/M
        frame=np.asarray(dec(catmull(u,p0,p1,p2,p3)),np.float32)
        proc.stdin.write(grade(frame).tobytes())
        if device=="mps": torch.mps.empty_cache()
        idx+=1
        if idx%24==0: print(f"  {idx}/{total}",flush=True)
proc.stdin.close(); proc.wait()
print("wrote",OUT)
