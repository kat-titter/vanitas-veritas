# vanitas veritas

**No water, no dream.** A sink you can't wash your hands in: its water is a GPU dreaming vanitas still lifes without end, poured from the tap to the drain. By Katherine Titterton, San Francisco, 2026.

The water, live: [**veritas**](https://kat-titter.github.io/veritas/). The piece: [**the doc**](https://kat-titter.github.io/vanitas-veritas/documents/Vanitas%20Veritas%20-%20Web.dc.html). Why it is this way and how it works underneath: [**the black paper**](https://kat-titter.github.io/veritas/blackpaper.html).

## 100% AI, one human in the loop

Every line of code in this repository and every word of its documents was written by Claude Code. AI-generated, all of it: the spring, the basin, the doc, this README. The water looks like slime because it is slop (the piece began for tiat's *Epistemologies of Slop*), and I wanted the making to be as honest as the water.

What I did was choose. Midjourney dreamed far more pictures than anyone needs; I kept eight. Claude proposed, and I kept or cut, every time. Those picks are the only control in the system, the human in the loop, the circle in the doc. Everything else is the machine.

Vanitas painters put a skull among the flowers and a soap bubble beside it: *homo bulla*, a person is a bubble. *Memento mori.* In San Francisco in 2026 the skull wears a new face, the fear that AI ends us, and the bubble is the one we are all standing in, waiting to hear it pop. This sink takes the temperature of the city now. Reach in. The water slips away.

## How a picture reaches the basin

Gold is a human choice; grey is the machine. Read from [`code/sink.py`](code/sink.py) and [`verse/sync.html`](verse/sync.html).

```mermaid
flowchart TB
  subgraph taste["taste: her choices"]
    MJ["Midjourney, her style reference"]
    MOOD["8 pictures she kept<br/>source/moodboard"]
    INBOX["new Midjourney pictures,<br/>saved by hand to source/mj_inbox"]
    MJ -->|she picks| MOOD
  end
  subgraph spring["the spring: code/sink.py on an Apple-silicon Mac"]
    WORDS["a new prompt in her recipe's words<br/>vanitas, flower, skull, soap bubble"]
    KEY["a dream: img2img in latent space<br/>Stable Diffusion 1.5 + LCM-LoRA, 10 steps,<br/>pulled toward one of her pictures"]
    WAY["3 waypoints, bent toward a third picture"]
    WALK["Catmull-Rom walk through them<br/>12 frames a stretch, VAE decode, 640 x 480"]
    WATCH["light watch: past her range,<br/>the next dream pulls harder"]
    GRADE["palette lock<br/>code/harmonize.py"]
    UP["Real-ESRGAN x4 on the Neural Engine<br/>code/upscale.py, its own process"]
  end
  subgraph feed["the frame feed: spring_feed/"]
    FRAMES["2560 x 1920 frame + 1280 x 960 copy<br/>one every 2.5 to 3.5 s"]
    NOW["now.json: newest frame, prompt, tap"]
    TUN["Cloudflare quick tunnel<br/>verse/spring.json points to it"]
    RES["the reservoir: dreams stored earlier,<br/>poured on the web while the spring sleeps"]
  end
  subgraph basin["veritas: verse/sync.html, WebGL2"]
    POLL["polls now.json, crossfades in the new frame"]
    DYE["the dream poured as dye at the tap,<br/>drained at the hole"]
    FLUID["stable fluids, 256 x 256: curl, force,<br/>advect, 36 pressure steps, project"]
    SHOW["glass, soap bubbles, caustics, soft tone"]
  end
  subgraph visitor["the visitor"]
    HAND["a hand in the water"]
    NOSTR["Nostr relays: every basin<br/>feels every hand"]
    CAM["at the sink: a face, held in memory,<br/>steers the dream (IP-Adapter)"]
    LEVER["the faucet handle: hold it,<br/>and every basin drains"]
  end
  MOOD --> KEY
  INBOX -->|the next dream| KEY
  WORDS --> KEY --> WAY --> WALK
  WALK --> WATCH -.-> KEY
  WALK --> GRADE --> UP --> FRAMES --> NOW --> TUN
  TUN --> POLL --> DYE
  RES -.->|no spring answers| POLL
  FLUID --> DYE --> SHOW
  HAND --> FLUID
  HAND <--> NOSTR
  CAM --> KEY
  LEVER --> NOW
  classDef human fill:#2a1f12,stroke:#E2A461,color:#F0ECE4
  classDef machine fill:#16171a,stroke:#8A8378,color:#ECE7DD
  class MJ,MOOD,INBOX,HAND,LEVER human
  class WORDS,KEY,WAY,WALK,WATCH,GRADE,UP,FRAMES,NOW,TUN,RES,POLL,DYE,FLUID,SHOW,NOSTR,CAM machine
```

## Kept small, kept running

Each choice was measured on an Apple M5 with 16 GB.

- **2.3 GB of GPU memory**: the model in half precision; only the decoder in full, which keeps colours clean.
- **Memory handed back** after every dream and stretch: the process went from 10 GB to 5.8 GB.
- **The upscaler in its own process**, on the Neural Engine: Core ML holds Python's lock, so it cannot share one with the dreaming.
- **No black frames**: attention slicing turns fp16 dreams to NaN on Apple GPUs, so it is off, and an empty dream raises instead of pouring.
- **It keeps flowing**: a GPU error restarts from the last dream; a stalled upscaler gives a plainly enlarged frame and restarts; six frames wait in a queue poured every 2.5 to 3.5 s.
- **Little kept**: the last 60 frames on disk; prompts walked by a stride, never stored; the place in them survives a restart. A face at the sink is never written to disk.
- **Little shown**: the spring serves only the page, the newest-frame note and the frames, never its key or its state.
- **The basin at 60 fps** on a 1440 x 900 retina screen in Chrome: bubbles far from a pixel are skipped before any trig.

## Run it

On any Apple-silicon Mac:

```bash
caffeinate -i python3 code/sink.py            # veritas at http://127.0.0.1:8770/
caffeinate -i python3 code/sink.py --public   # and to everyone, through a Cloudflare quick tunnel
python3 code/sink.py --sheet 8                # eight dreams on one contact sheet, timed, then stop
```

On the sink's own Mac mini, for good:

```bash
bash code/setup_sink.sh     # packages, models, cloudflared, two test dreams
bash code/sink.sh install   # the spring and the full-screen page, at every login
```

The moodboard lives in `source/moodboard/` and the Real-ESRGAN weights in `code/models/` (both local only; `setup_sink.sh` fills them). `--public` writes each new tunnel address to `verse/spring.json`, so the plain veritas address finds the water.

## Files

```
code/      the spring and the loop it grew from (Python)
verse/     veritas, the black paper, and the script that publishes them
documents/ the doc, with its pictures
.claude/   the render-loop skill that made the 2026 loop
```

| path | what it is |
|---|---|
| [`code/sink.py`](code/sink.py) | the spring: dreams, walks, upscales, pours, serves veritas |
| [`code/upscale.py`](code/upscale.py) | Real-ESRGAN x4: Neural Engine for the spring, GPU for the loop |
| [`code/latent.py`](code/latent.py) | slerp, Catmull-Rom and the VAE's way in and out |
| [`code/harmonize.py`](code/harmonize.py) | the palette lock, the one grade every script uses |
| [`code/setup_sink.sh`](code/setup_sink.sh), [`code/sink.sh`](code/sink.sh) | the sink's computer: install once, then run for good |
| [`code/loop_dream.py`](code/loop_dream.py), [`code/loop_render.py`](code/loop_render.py), [`code/order_preview.py`](code/order_preview.py) | the 2026 loop the spring grew from: dream the anchors, render at 4K, try loop orders fast |
| [`verse/sync.html`](verse/sync.html) | veritas: one page, WebGL2, no build step |
| [`verse/deploy_verse.py`](verse/deploy_verse.py) | publishes veritas and the black paper to kat-titter.github.io/veritas |
| [`documents/web_copies.py`](documents/web_copies.py) | the doc's pictures as web copies under 1 MB; the full-size masters stay local |

## Colophon

Stable Diffusion 1.5 with LCM-LoRA, IP-Adapter, Real-ESRGAN, stable fluids (Stam, 1999), Nostr; Midjourney for the style, by hand. Code and documents written by Claude Code (Anthropic), picked and steered by the artist. Code under the [MIT License](LICENSE); the images are the artist's.

## History

Commit messages were reworded on 2026-12-06 to describe the changes only; the files at every commit are unchanged.
