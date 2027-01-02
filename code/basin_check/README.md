# basin_check

Measures how often the basin reads as its subject. It opens the real page (`verse/sync.html`, untouched) in headless
Chrome on a virtual clock, pours a stored feed into it at the spring's cadence, keeps one capture per simulated
second, and has CLIP name what it sees in each capture and in the frame being poured. The black paper's Figure 4
(eight captures picked by rank, CLIP's number under each), the water rows of its Figure 2 and the README's table come from it.

```bash
python3 code/basin_check/sweep.py table
```

That one command records and scores the nine runs behind the table:

| run | seconds | the row it measures | measured 14 Dec 2026 |
|---|---|---|---|
| `water` | 200 | the water alone | 75% |
| `glass` | 200 | + glass and wet light | 69% |
| `folds` | 200 | + the drain's folds | 46% |
| `bubbles`, `bubbles_seed7`, `bubbles_seed99` | 200 | + soap bubbles, as it was; three bubble placements | 33, 46, 55% |
| `bloom` | 200 | bloom + half-size bubbles, as it is | 65% |
| `before387`, `after387` | 387 | the whole feed, before and after | 25%, 53% |

**The feed is outside git.** The runs pour `_order_tests/timelapse/A`: 129 frames, `f000.jpg` to `f128.jpg`, with
`data.js` beside the folder naming each frame's kind and words. `BASIN_FEED` points at a copy elsewhere. Without
that feed the numbers cannot be reproduced; any stored walk of `code/spring.py` in the same layout gives its own.

| file | job |
|---|---|
| `serve.py` | serves the page with `harness.js` injected, the feed, and takes the captures back |
| `harness.js` | the virtual clock, the seeded random, the stored feed as `now.json`, one capture a second; on request the light's switch and a hand |
| `run.py` | one recording in headless Chrome: `run.py <run> "<page params>" [secs] ["<h_ params>"]` |
| `score.py` | CLIP ViT-B/32 on each capture and its frame; writes `runs/<run>/scores.json` |
| `sweep.py` | records a list of runs one at a time, then scores them |
| `figure.py` | the black paper's Figure 4 from one scored run: ranks the seconds, takes the middle one of each eighth, writes the web copies (`documents/assets/basin_clip_<run>_c<capture>.webp`) and the section. A still's name says which capture of which run it holds, so no later pick changes a picture the published paper is showing; stills the paper no longer names can go once it is published. A run is read up to its first black capture, and a run that set anything else on the page is refused (the figure is of the page as published). The caption's date is the `day` that `run.py` writes into `meta.json`. Checks: `test_figure.py` |

It needs Chrome, and for the scorer numpy, pillow, torch and transformers (run with torch 2.8.0 and transformers
4.57.6, the CLIP weights in the local cache, `HF_HUB_OFFLINE=1`). Captures land in `runs/`, ignored by git;
`BASIN_RUNS` moves them.

Beside a live spring on the same machine, each recording slowed the spring from about 4 to 8 to 10 s a frame while
it ran, and scoring takes about 1.5 GB. Stop the spring first, or set `BASIN_SPRING` to its `spring_feed/now.json`
and the sweep stops before a recording once that spring has gone quiet.

A recording can act on the basin. `h_light=20,28,60` switches the light off at 20 s, on at 28 s and off again at
60 s. `h_hand=40,46,0.27:0.62,0.34:0.47` presses a hand into the water at 40 s, draws it through the points at an
even pace and lifts it at 46 s (basin units: `0.5:0.5` is the drain, u to the right, v up). The page is sent the
pointer events a finger sends, so the hand does what a visitor's does. Times go up and stay inside the recording;
a value that breaks this or cannot be read stops the run before its first capture, and `run.py` prints which.
`node --test code/basin_check/harness.test.mjs` checks all of this without a browser or a feed.

A slow spring is one parameter: `run.py slow "" 230 h_cad=4.5` pours the feed at 4.5 s a frame. In
`runs/slow/meta.json`, each row's `bloom.on` says whether the bloom was open in that second; it should be for every
row whose `seq` is a multiple of 16, a dream frame.

A recording can go black part-way: beside a busy spring on 31 Dec 2026 the headless page lost its canvas at second 200 and
every later capture was black while the feed kept advancing. `figure.py` reads a run up to its first black capture and says in
the caption where that was; `score.py`'s own line for such a run still counts the black captures.
