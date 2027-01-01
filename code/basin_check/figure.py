#!/usr/bin/env python3
"""The black paper's Figure 4 from one scored run: eight captures of the basin, picked by rank, with CLIP's number under each.
  python3 figure.py <run> [--write] [--to N]   prints the picks; --write makes the web copies and rewrites the block
                                         between the <!-- fig:clip --> markers in verse/blackpaper.html
For every captured second after the basin has filled (t >= 15 s), score.py kept CLIP's probabilities over its five labels for the
capture ('p') and the label it gave the frame being poured ('raw_top'). The number under a picture is the probability CLIP
gives, in the basin, to that label: the subject poured. A second is legible when that label is also CLIP's first choice in the
basin (score.py's 'same'). Seconds whose frame CLIP itself reads as fluid have no subject to find; they count as not legible in
the run's share and stay out of the ranking.
The rule for the pictures: rank the seconds by that probability, cut the ranking into eight equal parts, take the middle second
of each. Nothing is picked by eye. Web copies: documents/assets/basin_clip_<1-8>.webp, 480 px wide."""
import json, os, sys, time
from PIL import Image, ImageStat
from serve import RUNS, ROOT
N = 8; NAMES = ['skull', 'flower', 'soap bubble', 'face', 'fluid']; FLUID = 4
ASSETS = os.path.join(ROOT, 'documents', 'assets'); SITE = 'https://kat-titter.github.io/vanitas-veritas/documents/assets/'
def load(run, to=1e9):
    d = json.load(open(os.path.join(RUNS, run, 'scores.json'))); live = [r for r in d['rows'] if 15 <= r['t'] < to]
    for r in live: r['q'] = r['p'][r['raw_top']] if r['raw_top'] != FLUID else None; r['ok'] = r['top'] == r['raw_top'] != FLUID; r['s'] = int(r['t'])   # 's': the second on the page's clock; 'n' only names the capture's file
    own = [q for q in d.get('url', '').lstrip('?').split('&') if q and not q.startswith(('spring=', 'solo', 'reservoir=', 'h_'))]   # what the run set on the page beyond the recorder's own switches
    page = 'the page as published' if not own else f'the page with <code>?{"&amp;".join(own)}</code>'
    return {'same': 100*sum(r['ok'] for r in live)/len(live), 'raw_reads': 100*sum(r['raw_top'] != FLUID for r in live)/len(live), 'page': page}, live
def still(run, k): return f'basin_clip_{run}_{k}.webp'   # named by run: a new run never changes a picture the published paper is already showing
def put(f, a, b, new):                                   # the text between two markers, replaced whole. Both markers are found before the file is touched, and the new page is swapped in from a finished copy
    s = open(f).read()
    if s.count(a) != 1 or s.count(b) != 1 or s.index(a) > s.index(b): sys.exit(f'{f}: the markers {a.strip()} and {b.strip()} are not there once each, in order; nothing written')
    if new is not None: open(f + '.tmp', 'w').write(s[:s.index(a) + len(a)] + new + s[s.index(b):]); os.replace(f + '.tmp', f)
def picks(live):
    ranked = sorted((r for r in live if r['q'] is not None), key=lambda r: (r['q'], r['n']))
    if len(ranked) < N: sys.exit(f'{len(ranked)} seconds with a subject in the frame poured: {N} pictures need at least {N}; nothing written')
    return ranked, [ranked[int((k + .5)*len(ranked)/N)] for k in range(N)]
def html(run, S, live, ranked, chosen, sizes, to):
    tile = []; day = time.strftime('%-d %b %Y', time.localtime(os.path.getmtime(os.path.join(RUNS, run, 'meta.json'))))
    kinds = sorted({NAMES[r['raw_top']] for r in live})   # what CLIP read the frames poured in these seconds as
    only = f"Every second here pours a {kinds[0]}; the feed's flower walk falls outside this run. " if kinds == ['skull'] else ''   # never beside the fluid sentence below: that one needs a frame read as fluid
    unread = len(live) - len(ranked); part = f' (seconds 15 to {int(to) - 1}; the recorder lost its canvas after that)' if to < 1e9 else ''
    for k, r in enumerate(chosen, 1):
        w, h = sizes[k - 1]; pct = round(100*r['q']); subj = NAMES[r['raw_top']]; top = NAMES[r['top']]
        tile.append(f'        <div class="tile"><img src="{SITE}{still(run, k)}" width="{w}" height="{h}" loading="lazy" alt="the basin at second {r["s"]} of the run: CLIP names {top}, and gives the {subj} poured {pct}%">'
                    f'<i class="bar" style="--q:{r["q"]:.3f}"></i><span class="pct">{pct}%</span><span class="note">CLIP names {top}</span></div>')
    ticks = '<path d="' + ''.join(f'M{100*r["q"]:.1f} 6V12' for r in ranked) + '"/>'       # one tick a second, at its number
    marks = '<path class="pk" d="' + ''.join(f'M{100*r["q"]:.1f} 0V12' for r in chosen) + '"/>'  # the eight shown
    return f'''    <h3>CLIP finds the dream&rsquo;s subject in the basin for {S["same"]:.0f}% of the seconds</h3>
    <p>The real page was recorded on a stored feed, one capture a second. CLIP<sup class="ref"><a href="#r36">36</a></sup> chose among skull, flower, soap bubble, face and abstract fluid, for each capture and for the frame being poured into it. A second is legible when the basin gets the frame&rsquo;s answer; a blind guess among the five is 20%.</p>
    <figure>
      <!-- Figure 4 is drawn by rule, not by hand: code/basin_check/figure.py {run}. Run {run}: {len(live)} seconds, {len(ranked)} with a subject in the frame poured; legible {S["same"]:.1f}%. Picks are the middle second of each eighth of the ranking: seconds {", ".join(str(r["s"]) for r in chosen)}. -->
      <div class="tiles clip">
{chr(10).join(tile)}
      </div>
      <div class="lk" role="img" aria-label="Key: the bar under each picture runs from white, less legible, to gold, more legible, and grows with the number. Each tick is one second of the run; the eight tall ticks are the pictures shown. A blind guess among five labels is 20%.">
        <span>less legible</span>
        <div class="ramp"><svg viewBox="0 0 100 12" preserveAspectRatio="none" aria-hidden="true">{ticks}{marks}</svg><i></i><div class="sc"><span style="left:0">0%</span><span style="left:20%">20% a blind guess</span><span style="left:100%">100%</span></div></div>
        <span>more legible</span>
      </div>
      <figcaption><b>Figure 4. The basin at eight seconds of one recording, from least to most legible.</b> Under each: the probability CLIP gives the subject being poured, and the label it names first. The seconds were ranked by that number and the middle one of each eighth is shown; each tick on the key is one second. Run <code>{run}</code>, {day}: {len(live)} s of {S["page"]}{part}. Source: <a class="src" href="https://github.com/kat-titter/vanitas-veritas/tree/main/code/basin_check">code/basin_check</a>.</figcaption>
    </figure>
    <p class="note">Limits: one stored feed, at 1200 &times; 813. {only}{f"In {unread} of the {len(live)} s CLIP reads the poured frame itself as fluid (a flower too abstract for it): they count as not legible and are not ranked. " if unread else ""}Neighbouring seconds are alike, so the share rests on far fewer independent looks than seconds. CLIP missed plain faces in an earlier test. The settings behind this water: <a href="#params">Figure 2</a>.</p>'''
if __name__ == '__main__':
    run = sys.argv[1]; to = float(sys.argv[sys.argv.index('--to') + 1]) if '--to' in sys.argv else 1e9   # --to N: only the seconds before N, for a recording that died there
    S, live = load(run, to); ranked, chosen = picks(live); ims = []
    paper = os.path.join(ROOT, 'verse', 'blackpaper.html'); marks = ('<!-- fig:clip -->\n', '\n    <!-- /fig:clip -->')
    if '--write' in sys.argv: put(paper, *marks, None)   # the markers are checked before any still is written
    dark = [r['s'] for r in live if ImageStat.Stat(Image.open(os.path.join(RUNS, run, f"c{r['n']:04d}.jpg")).convert('L').resize((60, 40))).mean[0] < 3]
    if len(dark) > 5: sys.exit(f'{run}: {len(dark)} captures are black, from second {dark[0]}: the recorder lost its canvas; record again')   # seen 31 Dec 2026, beside a busy spring
    for k, r in enumerate(chosen, 1):
        im = Image.open(os.path.join(RUNS, run, f"c{r['n']:04d}.jpg")).convert('RGB'); ims.append(im.resize((480, round(480*im.height/im.width)), Image.LANCZOS))
        print(f"{k}: second {r['s']:3}  frame {r['seq']:3}  poured {NAMES[r['raw_top']]:11}  CLIP names {NAMES[r['top']]:11}  {100*r['q']:5.1f}%  legible {r['ok']}", file=sys.stderr)
    print(f"{run}: {len(live)} s, {len(ranked)} ranked, legible {S['same']:.1f}%, frames poured read {S['raw_reads']:.1f}%", file=sys.stderr)
    if '--write' in sys.argv:
        block = html(run, S, live, ranked, chosen, [im.size for im in ims], to)
        for k, im in enumerate(ims, 1): im.save(os.path.join(ASSETS, still(run, k)), 'WEBP', quality=72, method=6)
        put(paper, *marks, block); print(f'figure written into {paper}', file=sys.stderr)
