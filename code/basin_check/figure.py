#!/usr/bin/env python3
"""The black paper's Figure 4 from one scored run: eight captures of the basin, picked by rank, with CLIP's number under each.
  python3 figure.py <run> [--write]      prints the picks; --write makes the web copies and rewrites the block
                                         between the <!-- fig:clip --> markers in verse/blackpaper.html
For every captured second after the basin has filled (t >= 15 s), score.py kept CLIP's probabilities over its five labels for the
capture ('p') and the label it gave the frame being poured ('raw_top'). The number under a picture is the probability CLIP
gives, in the basin, to that label: the subject poured. A second is legible when that label is also CLIP's first choice in the
basin (score.py's 'same'). Seconds whose frame CLIP itself reads as fluid have no subject to find; they count as not legible in
the run's share and stay out of the ranking.
The rule for the pictures: rank the seconds by that probability, cut the ranking into eight equal parts, take the middle second
of each. Nothing is picked by eye.
A black capture is the recorder failing, not the basin (31 Dec 2026: the headless page lost its canvas beside a busy spring), so
a run is read up to its first black capture and the caption says where that was. The figure counts seconds, so it reads only
runs recorded at one capture a second.
The figure is of the page as published: a run that set anything else on the page is refused, and only the names of what
it set are printed, since a value can be a key. The date in the caption is the 'day' run.py wrote into meta.json.
Web copies: documents/assets/basin_clip_<run>_c<capture>.webp, 480 px wide. A name says which capture of which run it holds,
so no later pick changes a picture the published paper is showing; a name that already holds another picture is refused."""
import io, json, os, sys, time
from serve import RUNS, ROOT                            # PIL is imported where a picture is opened, so test_figure.py runs with no installed package
N = 8; NAMES = ['skull', 'flower', 'soap bubble', 'face', 'fluid']; FLUID = 4
ASSETS = os.path.join(ROOT, 'documents', 'assets'); SITE = 'https://kat-titter.github.io/vanitas-veritas/documents/assets/'
def keep(rows, black):                                   # the seconds the figure reads; the second of the first black capture if there is one; whether every capture from there on is black
    live = [dict(r, s=int(r['t'])) for r in rows if r['t'] >= 15]   # 's': the second on the page's clock; 'n' only names the capture's file
    secs = [r['s'] for r in live]
    if not live or secs != list(range(secs[0], secs[0] + len(secs))): sys.exit('the run is not one capture a second from second 15 on: the figure counts seconds; nothing written')
    cut = next((r['s'] for r in live if black(r)), None)
    rest = cut is not None and all(black(r) for r in live if r['s'] > cut)
    if cut is not None: live = [r for r in live if r['s'] < cut]
    for r in live: r['q'] = r['p'][r['raw_top']] if r['raw_top'] != FLUID else None; r['ok'] = r['top'] == r['raw_top'] != FLUID
    return live, cut, rest
def load(run):
    from PIL import Image, ImageStat
    d = json.load(open(os.path.join(RUNS, run, 'scores.json')))
    m = json.load(open(os.path.join(RUNS, run, 'meta.json')))
    live, cut, rest = keep(d['rows'], lambda r: ImageStat.Stat(Image.open(os.path.join(RUNS, run, f"c{r['n']:04d}.jpg")).convert('L').resize((60, 40))).mean[0] < 3)
    if extra(d.get('url', '')): sys.exit(f"{run} set {', '.join(extra(d['url']))} on the page: Figure 4 is of the page as published; nothing written")
    if not m.get('day'): sys.exit(f"{run}: meta.json has no 'day' (run.py writes it since 31 Dec 2026); add the recording's date as \"day\": \"YYYY-MM-DD\"; nothing written")
    ranked, chosen = picks(live)                         # exits, with a sentence, when too few seconds are left to rank
    return {'same': 100*sum(r['ok'] for r in live)/len(live), 'raw_reads': 100*sum(r['raw_top'] != FLUID for r in live)/len(live), 'day': time.strftime('%-d %b %Y', time.strptime(m['day'], '%Y-%m-%d')), 'cut': cut, 'rest': rest, 'view': f"{m['w']} &times; {m['h']}"}, live, ranked, chosen
def extra(url):                                          # the names, never the values, of what a run set on the page beyond what every recording sets: a value can be a key
    return sorted({q.split('=')[0] for q in url.lstrip('?').split('&') if q} - {'spring', 'solo', 'reservoir', 'h_run', 'h_secs'})
def black_note(S):                                       # one wording for the caption and the terminal: a blackout only when every later capture is black too
    return '' if S['cut'] is None else f'; its captures are black from second {S["cut"]}' if S['rest'] else f'; the capture at second {S["cut"]} is black and the run is read up to it'
def held(f, b): return os.path.exists(f) and open(f, 'rb').read() != b   # a still by this name that is another picture. The bytes are a fresh encode, so a changed encoder also lands here: the safe side
def still(run, r): return f"basin_clip_{run}_c{r['n']:04d}.webp"
def put(f, a, b, new):                                   # the text between two markers, replaced whole. Both markers are found before the file is touched, and the new page is swapped in from a finished copy
    s = open(f).read()
    if s.count(a) != 1 or s.count(b) != 1 or s.index(a) > s.index(b): sys.exit(f'{f}: the markers {a.strip()} and {b.strip()} are not there once each, in order; nothing written')
    if new is not None: open(f + '.tmp', 'w').write(s[:s.index(a) + len(a)] + new + s[s.index(b):]); os.replace(f + '.tmp', f)
def picks(live):
    ranked = sorted((r for r in live if r['q'] is not None), key=lambda r: (r['q'], r['n']))
    if len(ranked) < N: sys.exit(f'{len(ranked)} seconds with a subject in the frame poured: {N} pictures need at least {N}; nothing written')
    return ranked, [ranked[int((k + .5)*len(ranked)/N)] for k in range(N)]
def html(run, S, live, ranked, chosen, sizes):
    tile = []
    kinds = sorted({NAMES[r['raw_top']] for r in live})   # what CLIP read the frames poured in these seconds as
    only = f"Every second read here pours a {kinds[0]}, so other subjects are untested. " if len(kinds) == 1 and kinds[0] != 'fluid' else ''   # never beside the fluid sentence below: that one needs a frame read as fluid
    unread = len(live) - len(ranked); part = f', seconds {live[0]["s"]} to {live[-1]["s"]}' + black_note(S)
    for k, r in enumerate(chosen, 1):
        w, h = sizes[k - 1]; pct = round(100*r['q']); subj = NAMES[r['raw_top']]; top = NAMES[r['top']]
        tile.append(f'        <div class="tile"><img src="{SITE}{still(run, r)}" width="{w}" height="{h}" loading="lazy" alt="the basin at second {r["s"]} of the run: CLIP names {top}, and gives the {subj} poured {pct}%">'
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
      <figcaption><b>Figure 4. The basin at eight seconds of one recording, from least to most legible.</b> Under each: the probability CLIP gives the subject being poured, and the label it names first. The seconds were ranked by that number and the middle one of each eighth is shown; each tick on the key is one second. Run <code>{run}</code>, {S["day"]}: {len(live)} s of the page as published{part}. Source: <a class="src" href="https://github.com/kat-titter/vanitas-veritas/tree/main/code/basin_check">code/basin_check</a>.</figcaption>
    </figure>
    <p class="note">Limits: one stored feed, at {S["view"]}. {only}{f"In {unread} of the {len(live)} s CLIP reads the poured frame itself as fluid: those count as not legible and are not ranked. " if unread else ""}Neighbouring seconds are alike, so the share rests on far fewer independent looks than seconds. CLIP missed plain faces in an earlier test. The settings behind this water: <a href="#params">Figure 2</a>.</p>'''
if __name__ == '__main__':
    names = [a for a in sys.argv[1:] if not a.startswith('-')]; opts = {a for a in sys.argv[1:] if a.startswith('-')}
    if len(names) != 1 or opts - {'--write'}: sys.exit('python3 figure.py <run> [--write]')
    run = names[0]; paper = os.path.join(ROOT, 'verse', 'blackpaper.html'); marks = ('<!-- fig:clip -->\n', '\n    <!-- /fig:clip -->')
    if opts: put(paper, *marks, None)                    # the markers are checked before any still is written
    from PIL import Image
    S, live, ranked, chosen = load(run); made = []
    for k, r in enumerate(chosen, 1):
        im = Image.open(os.path.join(RUNS, run, f"c{r['n']:04d}.jpg")).convert('RGB'); im = im.resize((480, round(480*im.height/im.width)), Image.LANCZOS)
        b = io.BytesIO(); im.save(b, 'WEBP', quality=72, method=6); f = os.path.join(ASSETS, still(run, r)); made.append((f, b.getvalue(), im.size))
        if opts and held(f, b.getvalue()): sys.exit(f'{f} holds another picture: a run of this name was recorded before and the paper may be showing it. Record under a new name; nothing written')
        print(f"{k}: second {r['s']:3}  frame {r['seq']:3}  poured {NAMES[r['raw_top']]:11}  CLIP names {NAMES[r['top']]:11}  {100*r['q']:5.1f}%  legible {r['ok']}", file=sys.stderr)
    print(f"{run}: {len(live)} s (seconds {live[0]['s']} to {live[-1]['s']}{black_note(S)}), {len(ranked)} ranked, legible {S['same']:.1f}%, frames poured read {S['raw_reads']:.1f}%", file=sys.stderr)
    if opts:
        block = html(run, S, live, ranked, chosen, [m[2] for m in made])
        for f, b, _ in made: open(f, 'wb').write(b)
        put(paper, *marks, block); print(f'figure written into {paper}', file=sys.stderr)
