#!/usr/bin/env python3
# Checks of figure.py that need no run, no model, no picture and no installed package:   python3 code/basin_check/test_figure.py
#   the seconds   read from second 15, up to the first black capture; refused unless one capture a second
#   the picks     the middle second of each eighth of the ranking, least to most legible; refused under eight
#   the stills    named by run and capture
#   the paper     left as it was when a marker is missing
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figure
def rows(n, step=1.0, start=0): return [{'n': i, 't': start + i*step + .02, 'seq': i//3, 'top': 0, 'raw_top': 0, 'p': [i/(n + 1), 0, 0, 0, 0]} for i in range(n)]
class Figure(unittest.TestCase):
    def test_seconds(self):
        live, cut = figure.keep(rows(60), lambda r: r['n'] >= 40)
        self.assertEqual(([r['s'] for r in live][0], [r['s'] for r in live][-1], cut), (15, 39, 40))   # nothing black is read, and the cut is the first black second
        live, cut = figure.keep(rows(60), lambda r: False); self.assertEqual((len(live), cut), (45, None))
        for bad in (rows(80, .5), rows(40, 2.0), rows(10)):                                            # two a second, one every two seconds, nothing from second 15
            with self.assertRaises(SystemExit): figure.keep(bad, lambda r: False)
    def test_picks(self):
        live, _ = figure.keep(rows(95), lambda r: False); ranked, chosen = figure.picks(live)           # 80 seconds, ranked by their number
        self.assertEqual([ranked.index(r) for r in chosen], [5, 15, 25, 35, 45, 55, 65, 75])
        with self.assertRaises(SystemExit): figure.picks(live[:7])
        fluid = [dict(r, raw_top=figure.FLUID) for r in rows(95)]; live, _ = figure.keep(fluid, lambda r: False)
        with self.assertRaises(SystemExit): figure.picks(live)                                          # a frame read as fluid has no subject to rank
    def test_stills(self): self.assertEqual(figure.still('a_run', {'n': 47}), 'basin_clip_a_run_c0047.webp')
    def test_paper(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'p.html'); open(f, 'w').write('head <!-- a -->\nold\n<!-- /a --> foot')
            figure.put(f, '<!-- a -->\n', '\n<!-- /a -->', 'new'); self.assertEqual(open(f).read(), 'head <!-- a -->\nnew\n<!-- /a --> foot')
            for a, b in (('<!-- a -->\n', '\n<!-- gone -->'), ('<!-- gone -->', '\n<!-- /a -->'), ('\n<!-- /a -->', '<!-- a -->\n')):
                with self.assertRaises(SystemExit): figure.put(f, a, b, 'lost')
            self.assertEqual((open(f).read(), os.listdir(d)), ('head <!-- a -->\nnew\n<!-- /a --> foot', ['p.html']))
if __name__ == '__main__': unittest.main()
