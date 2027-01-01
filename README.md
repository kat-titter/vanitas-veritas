# vanitas veritas

Bowed over a sink, a figure brings up something gold: treasure, or vomit… a *memento mori* for the age of slop.

**No water, no dream.** A sink you can't wash your hands in: its water is a GPU dreaming vanitas still lifes without end, poured from the tap to the drain. By Katherine Titterton, San Francisco, 2026.

The water, live: [**veritas**](https://kat-titter.github.io/veritas/). The piece: [**the doc**](https://kat-titter.github.io/vanitas-veritas/documents/Vanitas%20Veritas%20-%20Web.dc.html). Why it is this way and how it works underneath: [**the black paper**](https://kat-titter.github.io/veritas/blackpaper.html).

## 100% AI, one human in the loop

Every line of code in this repository and every word of its documents was written by Claude Code. AI-generated, all of it: the spring, the basin, the doc, this README. The water looks like slime because it is slop (the piece began for tiat's *Epistemologies of Slop*), and I wanted the making to be as honest as the water.

What I did was choose. Midjourney dreamed far more pictures than anyone needs; I kept eight. Claude proposed, and I kept or cut, every time. Those picks are the only control in the system, the human in the loop, the circle in the doc. Everything else is the machine.

Vanitas painters put a skull among the flowers and a soap bubble beside it: *homo bulla*, a person is a bubble. *Memento mori.* In San Francisco in 2026 the skull wears a new face, the fear that AI ends us, and the bubble is the one we are all standing in, waiting to hear it pop. This sink takes the temperature of the city now. Reach in. The water slips away.

## How a picture reaches the basin

White is a human choice; grey is the machine. Read from [`code/spring.py`](code/spring.py) and [`verse/sync.html`](verse/sync.html).

```mermaid
flowchart TD
  MJ["Midjourney"] -->|she keeps 8| MOOD["her 8 pictures"]
  INBOX["a new Midjourney picture"] -.->|joins, and is the next dream| MOOD
  MOOD -->|one, at random| DREAM
  LAST["the last dream"] -->|pulled 35 to 60% toward her picture,<br/>34 to 44% re-dreamed from new words| DREAM["a new dream<br/>SD 1.5 + LCM-LoRA"]
  DREAM -->|becomes the last dream| LAST
  DREAM -->|the way from the last dream,<br/>bent 20 to 40% toward a third picture| WAY["3 waypoints, dreamed"]
  WAY -->|one curve through them| WALK["16 frames a dream"]
  WALK -->|palette lock| GRADE["a graded frame,<br/>640 x 480"]
  GRADE -->|Real-ESRGAN x4,<br/>Neural Engine| UP["the frame at<br/>2560 x 1920"]
  UP -->|poured every 2.5 to 3.5 s| BASIN["veritas: the frame re-forms in water<br/>bloom, bubbles, glass, drain"]
  RES["stored dreams"] -.->|spring silent 20 to 28 s| BASIN
  HAND["a visitor's hand"] --> BASIN
  classDef human fill:#F0ECE4,stroke:#F0ECE4,color:#16171a
  classDef machine fill:#16171a,stroke:#8A8378,color:#ECE7DD
  class MJ,MOOD,INBOX,HAND human
  class LAST,DREAM,WAY,WALK,GRADE,UP,BASIN,RES machine
```

## A dream blooms, holds and dissolves

The frames the spring pours read as their subject 90% of the time; over six minutes of one stored feed the basin kept that for 25%. Recorded on the real page, with CLIP reading one capture a second, each step of the water was then measured in turn on 14 Dec 2026, every row over the same 200 s of that feed:

| stack | seconds the subject reads, over 200 s |
|---|---|
| the water alone | 75% |
| + glass and wet light | 69% |
| + the drain's folds | 46% |
| + soap bubbles, as it was | 33 to 55% (three recordings that differ in where the bubbles land) |
| **bloom + half-size bubbles, as it is** | **65%** |

Over the full six minutes the basin then read as its subject for 53% of the seconds, where it had read 25%. The drain became a hole that afternoon; the numbers have not been taken again with it. The bubbles are half the size, and from the middle of each walk the picture re-forms fast inside a front that opens from one spot, holds while the dream lands, then lets go. The page times it from the prompt, which changes on the frame after a dream; the spring is untouched. `?bloom=0&bubr=1` gives the water as it was. The walk-through, one walk second by second and every setting tried: [the black paper, section 04](https://kat-titter.github.io/veritas/blackpaper.html#bloom).

## Kept small, kept running

Each choice was measured on an Apple M5 with 16 GB.

- **4.8 GB of GPU memory**, the figure the spring logs after every dream: the model in half precision; only the decoder in full, which keeps colours clean.
- **Memory handed back** after every dream and stretch. The whole process measures 9.0 to 9.5 GB.
- **The upscaler and the frame decoder each in their own process**, on the Neural Engine and the GPU: Core ML holds Python's lock, so neither can share one with the dreaming.
- **No black frames**: attention slicing turns fp16 dreams to NaN on Apple GPUs, so it is off, and an empty dream raises instead of pouring.
- **It keeps flowing**: a GPU error restarts from the last dream; the Neural Engine is asked twice for a frame it refuses, which saved 25 of 26 in its first three days; a frame refused twice is enlarged plainly, and frames stay plain while a new upscaler loads beside the pour; six frames wait in a queue poured every 2.5 to 3.5 s.
- **Little kept**: the last 60 frames on disk; prompts walked by a stride, never stored; the place in them survives a restart. A face at the sink is never written to disk.
- **Little shown**: the spring serves only the page, the newest-frame note and the frames, never its key or its state.
- **The basin at 60 fps** on a 1440 x 900 retina screen in Chrome: bubbles far from a pixel are skipped before any trig.

## Sleepwalking: what the water shows

The spring sleepwalks. Each dream starts from the last one, pulled 35–60% toward one of the eight Midjourney pictures, and is then re-dreamed 34–44% from new words. The way to the next dream bends 20–40% toward a third picture, both picks at random, through three dreamed waypoints, and every frame between is read off one smooth curve: 16 frames a dream. The words come in a scrambled order, each dream's lying between two prompts. A dream, then a random walk to the next. A new subject arrives about every 42 s when the Mac is free, and later when it is busy.

### One dream, followed through the loop

The walk the spring poured on 28 December 2026 at 21:36:52: frames `f276746` to `f276761`, 39 s. Its words were `vanitas [skull, a face, eyes closed, a wristwatch], just before waking in cold light`, with a little of `[peony, soap bubble, hands under running water], drifting apart at first light`. Every dream below is a frame the spring wrote that night, in the order of the diagram above.

**1. One of my 8 pictures, the last dream, a new dream.**

![Three pictures side by side: a Midjourney picture of a skull made of white dots over a sleeping face; the last dream, a daisy with two gold bubbles; the new dream, a white skull in profile](documents/assets/ex_pull.webp)

Left, my picture. The spring does not log which of the eight it picks; this is the one the new dream most resembles in light and dark, so it is inferred. Middle, the last dream: a daisy and two bubbles. Right, the new dream: the daisy pulled toward my picture, then re-dreamed from the words.

**2. Three waypoints, dreamed; 16 frames a dream.**

![The walk's 16 frames in a four by four grid: the daisy loses its petals, a skull forms in profile, its teeth and eye sockets sharpen](documents/assets/ex_walk16.webp)

Read left to right, top to bottom. Each row ends on a dreamed place: waypoints 1, 2 and 3, then the new dream. The three frames before each are read off the curve.

**3. A graded frame, 640 x 480.**

![My Midjourney picture twice: as the spring holds it, and after the palette lock, cooler and with deeper blacks](documents/assets/ex_grade.webp)

The spring keeps no frame from before its palette lock, so the lock is shown on my picture instead: as the spring holds it, then graded. Cool monochrome, gold only where the source was warm, deeper blacks.

**4. The frame at 2560 x 1920.**

![The skull's teeth close up, twice: enlarged plainly, soft; and as Real-ESRGAN drew them, sharp](documents/assets/ex_upscale.webp)

The skull's teeth, one sixteenth of the frame. Left, enlarged plainly; right, Real-ESRGAN's own pixels. The 640 x 480 frame is not kept either, so the left half is the large frame reduced and enlarged again.

**5. veritas: the frame re-forms in water.**

![The new dream four times: as poured, then in the basin with water, with glass, and with bubbles; the drain is a dark hole on the skull's cheek](documents/assets/ex_basin.webp)

The new dream as poured, then the page itself 2 s later: with water, with glass, with bubbles. The dark hole is the drain. The skull still reads.

**Nothing said no to people.** Asked only for `vanitas`, Midjourney put a woman, eyes closed, into five pictures of five; asked for flower, skull and bubble, into none. No prompt asked for a person, and none carried `--no people`. That absence is kept on purpose: the face Midjourney supplied became part of the word list (`a face, eyes closed`), so faces and skulls surface in the basin.

**Two authors.** Midjourney is the human side: I picked the eight pictures, and the faces in them arrived uninvited. Stable Diffusion is the machine's side: it repaints 34–44% of each dream from the words.

**In the stored dreams.** When the spring sleeps, the web basin pours stored dreams. Among them are the three pictures behind the stills submitted to Currents in December 2026, each held for 15 s so it has time to form in the water.

## Run it

On any Apple-silicon Mac:

```bash
caffeinate -i python3 code/spring.py            # veritas at http://127.0.0.1:8770/
caffeinate -i python3 code/spring.py --public   # and to everyone, through a Cloudflare quick tunnel
python3 code/spring.py --sheet 8                # eight dreams on one contact sheet, timed, then stop
```

On the sink's own Mac mini, for good:

```bash
bash code/setup_sink.sh     # packages, models, cloudflared, two test dreams
bash code/sink.sh install   # the spring and the full-screen page, at every login
```

On any other Mac that should keep the public water running, with no one watching:

```bash
bash code/sink.sh spring    # only the spring, public: now, at every login, and again whenever it stops
bash code/sink.sh status    # is it running? its last lines
bash code/sink.sh remove    # stop, and no longer start at login
```

The moodboard lives in `source/moodboard/` and the Real-ESRGAN weights in `code/models/` (both local only; `setup_sink.sh` fills them). `--public` writes each new tunnel address to `verse/spring.json`, so the plain veritas address finds the water.

**Staying up.** A quick tunnel can be dropped by Cloudflare while `cloudflared` keeps running and retrying for ever. The spring asks `cloudflared` every 15 s whether it still holds a connection; after 60 s without one it starts `cloudflared` again alone, with the model loaded and the dream going on, and writes the new address to `verse/spring.json`, trying again at a doubling wait until the write lands. Tunnels that die young are started again at a doubling wait, from 10 s up to 5 minutes. A connection is not yet a reachable address: public DNS carries a new tunnel's name a few minutes later (208 s when measured), so the spring asks for the name, logs when it appears, and replaces a tunnel whose name is still missing after an hour, giving each next one twice as long. The longest wait measured was 17 minutes, with a second quick tunnel open from the same Mac, so only one is ever opened beside the water. `sink.sh` installs a launch agent (`~/Library/LaunchAgents/vanitas.veritas.spring.plist`) that starts the spring under `caffeinate`, starts it again when it exits, and logs to `~/Library/Logs/vanitas/`, where the spring keeps its log under about 4 MB. Its limits: a launch agent starts at login, not at power-on, so after a restart a Mac that waits at its login screen (FileVault on, or no automatic login) has no water until someone logs in; a closed lid or a network that is away still stops the water, and the basin pours its stored dreams meanwhile.

## Files

```
code/      the spring and the loop it grew from (Python)
verse/     veritas, the black paper, and the script that publishes them
documents/ the doc, with its pictures
.claude/   the render-loop skill that made the 2026 loop
```

| path | what it is |
|---|---|
| [`code/spring.py`](code/spring.py) | the spring: dreams, walks, upscales, pours, serves veritas, keeps its public tunnel up |
| [`code/test_tunnel.py`](code/test_tunnel.py) | checks of the tunnel's watchdog, the pointer's retries, the log's cap and the launch agent, with stand-ins for `cloudflared`, `gh` and `launchctl`: no GPU, no network |
| [`code/upscale.py`](code/upscale.py) | Real-ESRGAN x4: Neural Engine for the spring, GPU for the loop |
| [`code/latent.py`](code/latent.py) | slerp, Catmull-Rom and the VAE's way in and out |
| [`code/harmonize.py`](code/harmonize.py) | the palette lock, the one grade every script uses |
| [`code/test_spring.py`](code/test_spring.py) | checks of the spring that need no GPU: the walk's order pinned with stand-in dreams, the page's walk length against the spring's, what a basin may fetch |
| [`code/setup_sink.sh`](code/setup_sink.sh), [`code/sink.sh`](code/sink.sh) | the sink's computer: install once, then run for good |
| [`code/loop_dream.py`](code/loop_dream.py), [`code/loop_render.py`](code/loop_render.py), [`code/order_preview.py`](code/order_preview.py) | the 2026 loop the spring grew from: dream the anchors, render at 4K, try loop orders fast |
| [`code/basin_check/`](code/basin_check/README.md) | the recorder and scorer behind the black paper's bloom numbers: the real page on a virtual clock, a stored feed (kept outside git), CLIP reading one capture a second |
| [`verse/sync.html`](verse/sync.html) | veritas: one page, WebGL2, no build step |
| [`verse/deploy_verse.py`](verse/deploy_verse.py) | publishes veritas and the black paper to kat-titter.github.io/veritas. Run it after every merge that touches `verse/`: this repository's own Pages copy hands its visitors on to that site, so the site must hold what main holds |
| `documents/assets/basin_*.webp` | the black paper's 12 stills of the basin; the paper is published at kat-titter.github.io/veritas and loads them from here by absolute address, and `deploy_verse.py` stops if one is missing |
| [`documents/web_copies.py`](documents/web_copies.py) | the doc's pictures as web copies under 1 MB; the full-size masters stay local |

## Colophon

Stable Diffusion 1.5 with LCM-LoRA, IP-Adapter, Real-ESRGAN, stable fluids (Stam, 1999), Nostr; Midjourney for the style, by hand. Code and documents written by Claude Code (Anthropic), picked and steered by the artist. Code under the [MIT License](LICENSE); the images are the artist's.

## History

Commit messages were reworded on 2026-12-06 to describe the changes only; the files at every commit are unchanged.
