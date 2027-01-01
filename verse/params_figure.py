#!/usr/bin/env python3
"""The black paper's Figure 2: each setting with a search on record, the values tried on a line (or a grid where two were
varied together), the pick ringed in gold.   python3 verse/params_figure.py   rewrites the block between the
<!-- fig:params --> markers in verse/blackpaper.html. Every value below names where it is recorded; nothing is drawn that
was not tried. x = 14 + 320 px across each row's own range, the axis at y = 26 (log for the re-form rate)."""
import math, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
SPRING = 'https://github.com/kat-titter/vanitas-veritas/blob/6a83591/code/spring.py#L'
SYNC = 'https://github.com/kat-titter/vanitas-veritas/blob/88de36e7c86227b6a7b82a0cbf8a371e8e47bcf3/verse/sync.html#L'
# a point: (value, measure or '', picked)     a span: ((from, to), '', picked)
DREAM = [  # picked by eye; commits 02d88eb, 19c02d7 (26 Oct 2026), 97c164f, 568964d; the time lapse of 14 Dec 2026 (B, C)
    ('dream strength', 'share of the picture redrawn', (.2, .7), (.2, .3, .4, .5, .6, .7), [((.26, .37), '', 0), ((.34, .44), '', 1), ((.42, .58), '', 0), ((.48, .56), '', 0), ((.55, .65), '', 0), ((.58, .66), '', 0)],   # .42-.58 until 26 Oct (02d88eb removes it); .48-.56 proposed 12 Dec; .55-.65 measured on a branch 9 Dec (152561e), not adopted; .58-.66 the 14 Dec time lapse
     'The subject just surfaces, barely clear. Lower was a fluid blur; from .60 up it is crisp, loses the sparks and reads as stock Stable Diffusion.', SPRING + '49', 'spring.py:49'),
    ('frames a dream', 'one poured every 2.5 to 3.5 s', (8, 56), None, [(8, '', 0), (16, '', 1), (48, '', 0)],   # 8: measured on a branch on 9 Dec with a 20 s hold (152561e), not adopted; 48: 25 Oct to 9 Dec (97c164f, 568964d)
     'A new subject about every 45 s, so a 20 s visitor has an even chance of seeing one become the next. At 48 a dream took two minutes; 8, with a 20 s hold, was measured and not adopted.', SPRING + '53', 'spring.py:53'),
    ('second prompt', 'its weight in the words', (0, .5), (0, .1, .2, .3, .4, .5), [((.08, .25), '', 1), ((.15, .45), '', 0)],
     'A trace of a second prompt, so the first still names the picture.', SPRING + '50', 'spring.py:50'),
    ('waypoint strength', 'the three stops between dreams', (.3, .7), (.3, .4, .5, .6, .7), [((.40, .46), '', 1), ((.55, .62), '', 0)],
     'Softened on 26 Oct, the day the dreams were. The reason is not on record.', SPRING + '51', 'spring.py:51'),
]
WATER = [  # % of seconds legible, CLIP, 200 s recordings of 14 Dec 2026 (currents_2027/PROGRESS.md, that date); 33-55 is the unchanged page, three recordings
    ('bubble size', 'as a multiple of the old size', (0, 1), None, [(0, '46', 0), (.2, '53', 0), (.5, '64', 1), (.7, '57', 0), (1, '33–55', 0)],
     'Half size reads best: 64, against a run-to-run band of 33 to 55. At .7 the margin over the band is 2 points. The bubbles stay.', SYNC + '72', 'sync.html:72'),
    ('the bloom opens', 'at this share of a walk', (.3, .7), None, [(.35, '75', 0), (.5, '65', 1), (.65, '47', 0)],
     'At 0.50 the water keeps 38% of each walk. Opening at 0.35 reads more and leaves the water 23%.', SYNC + '73', 'sync.html:73'),
    ('re-form rate', 'a second, log scale', (.05, 3), None, [(.05, '', 1), (.1, '23', 0), (.3, '39', 0), (1, '53', 0), (1.6, '', 1), (3, '55', 0)],
     'Two rates: 1.6 inside the bloom&rsquo;s front, 0.05 outside. One constant rate tops out near 55% and leaves no water.', SYNC + '251', 'sync.html:251'),
    ('drain&rsquo;s vortex', 'as a multiple of its strength', (0, 2), None, [(0, '48', 0), (.5, '44', 0), (1, '33–55', 1), (2, '25', 0)],
     'Unchanged. Weaker is inside the band, and the drain&rsquo;s look was already picked.', None, None),
]
def fmt(v): return ('%g' % v).replace('0.', '.') if isinstance(v, float) and v < 1 else '%g' % v
def row(name, unit, rng, ticks, items, why, href, src):
    lo, hi = rng; log = name == 're-form rate'
    X = lambda v: 14 + 320*((math.log(v/lo)/math.log(hi/lo)) if log else (v - lo)/(hi - lo))
    s = ['<line class="axl" x1="14" y1="26" x2="334" y2="26"/>', '<g class="tk">']
    spans = isinstance(items[0][0], tuple)
    won = set() if spans else {i[0] for i in items if i[2]}
    for v in (ticks or [i[0] for i in items]): s.append(f'<line x1="{X(v):.1f}" x2="{X(v):.1f}" y1="26" y2="31"/><text{" class=" + chr(34) + "w" + chr(34) if v in won else ""} x="{X(v):.1f}" y="44" text-anchor="middle">{fmt(v)}</text>')
    s.append('</g>'); top = 0; ends = []                           # where the last span of each lane ends: a span takes the lowest lane it clears by 6 px
    for v, m, pick in items:
        if spans:
            a, b = X(v[0]), X(v[1]); lane = next((i for i, e in enumerate(ends) if a >= e + 6), len(ends)); ends[lane:lane + 1] = [b]; y = 15 - 11*lane; top = min(top, y - 5)
            s.append(f'<rect class="sp" x="{a:.1f}" y="{y}" width="{b - a:.1f}" height="6" rx="3"><title>{fmt(v[0])} to {fmt(v[1])}{", the pick" if pick else ""}</title></rect>')
            if pick: s.append(f'<rect class="pk" x="{a - 4:.1f}" y="{y - 4}" width="{b - a + 8:.1f}" height="14" rx="7"/>')
        else:
            x = X(v)
            if m or not pick: s.append(f'<circle class="pt" cx="{x:.1f}" cy="26" r="3.6"><title>{fmt(v)}{": " + m + "% of seconds legible" if m else ""}{", the pick" if pick else ""}</title></circle>')
            if m: s.append(f'<text class="v" x="{x:.1f}" y="13" text-anchor="middle">{m}</text>')
            if pick: s.append(f'<circle class="pk" cx="{x:.1f}" cy="26" r="8"/>')
    picked = ' and '.join((f'{fmt(v[0])} to {fmt(v[1])}' if spans else fmt(v)) for v, m, p in items if p)
    link = f' <a class="src" href="{href}">{src}</a>' if href else ''
    return (f'        <div class="pr"><b>{name}<span>{unit}</span></b><svg viewBox="0 {top} 360 {48 - top}" role="img" aria-label="{re.sub("&rsquo;", "’", name)}: tried {len(items) - (2 if log else 0)} values; the pick is {picked}.">'
            + ''.join(s) + f'</svg><p>{why}{link}</p></div>')
def grid(title, cols, rows, cells, pick, foot):     # cells[r][c] = (text, 0-1 shade)
    out = [f'        <div class="pg"><b>{title}</b><div class="cells" style="grid-template-columns:auto repeat({len(cols)},minmax(44px,58px))"><span></span>' + ''.join(f'<span class="h">{c}</span>' for c in cols)]
    for r, name in enumerate(rows):
        out.append(f'<span class="h r">{name}</span>' + ''.join(f'<span class="c{" on" if sh > .5 else ""}{" pk" if (r, c) == pick else ""}" style="--s:{sh:.2f}">{t}</span>' for c, (t, sh) in enumerate(cells[r])))
    return ''.join(out) + f'</div><p>{foot}</p></div>'
def build():
    g1 = grid('dream strength &times; subjects in the prompt', ('.39', '.50', '.60', '.70'), ('one subject', 'three subjects'),
              [[(str(n), n/12) for n in (4, 8, 5, 8)], [(str(n), n/12) for n in (3, 7, 4, 4)]], (1, 0),   # _order_tests/strength/scores.json, 12 Dec 2026: 4 subjects x 3 starts a cell
              'Frames of 12 that CLIP read as their subject, before any water. The pick stayed at the lowest strength: the basin is what is judged, and from .60 the sparks go.')
    g2 = grid('the bloom &times; bubble size', ('full size', 'half size'), ('no bloom', 'bloom'),
              [[('33&ndash;55', .44), ('64', .64)], [('40', .40), ('65', .65)]], (1, 1),                    # PROGRESS.md 2026-12-14: bloom only 40, bubbles only 64, both 65
              '% of seconds legible. Half-size bubbles carry the number; the bloom brings the dots back while it is open.')
    return ('      <div class="prm">\n        <span class="g">the dream, picked by eye</span>\n' + '\n'.join(row(*r) for r in DREAM)
            + '\n        <span class="g">the water, by % of seconds CLIP finds legible (over each mark)</span>\n' + '\n'.join(row(*r) for r in WATER)
            + '\n        <div class="pgrids">\n' + g1 + '\n' + g2 + '\n        </div>\n      </div>')
if __name__ == '__main__':
    f = os.path.join(HERE, 'blackpaper.html'); a, b = '<!-- fig:params -->\n', '\n      <!-- /fig:params -->'; s = open(f).read()
    if s.count(a) != 1 or s.count(b) != 1 or s.index(a) > s.index(b): sys.exit(f'{f}: the markers {a.strip()} and {b.strip()} are not there once each, in order; nothing written')
    open(f + '.tmp', 'w').write(s[:s.index(a) + len(a)] + build() + s[s.index(b):]); os.replace(f + '.tmp', f); print('Figure 2 written into', f)   # built whole, then swapped in: a failure leaves the paper as it was
