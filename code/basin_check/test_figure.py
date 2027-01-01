#!/usr/bin/env python3
# Checks of figure.py that need no run, no model, no picture and no installed package:   python3 code/basin_check/test_figure.py
#   the seconds   read from second 15, up to the first black capture; refused unless one capture a second
#   the picks     the middle second of each eighth of the ranking, least to most legible; refused under eight
#   the page      a run that set anything else on the page is named by its switches, never their values; one black capture is not called a blackout
#   the stills    named by run and capture; a name holding another picture is seen
#   the paper     left as it was when a marker is missing
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figure
def rows(n, step=1.0, start=0): return [{'n': i, 't': start + i*step + .02, 'seq': i//3, 'top': 0, 'raw_top': 0, 'p': [i/(n + 1), 0, 0, 0, 0]} for i in range(n)]
class Figure(unittest.TestCase):
    def test_seconds(self):
        live, cut, rest = figure.keep(rows(60), lambda r: r['n'] >= 40)
        self.assertEqual((live[0]['s'], live[-1]['s'], cut, rest), (15, 39, 40, True))                 # nothing black is read; the cut is the first black second; black to the end
        live, cut, rest = figure.keep(rows(60), lambda r: r['n'] == 40); self.assertEqual((live[-1]['s'], cut, rest), (39, 40, False))   # one black capture: still cut there, and not called a blackout
        live, cut, rest = figure.keep(rows(60), lambda r: False); self.assertEqual((len(live), cut, rest), (45, None, False))
        for bad in (rows(80, .5), rows(40, 2.0), rows(10)):                                            # two a second, one every two seconds, nothing from second 15
            with self.assertRaises(SystemExit): figure.keep(bad, lambda r: False)
    def test_picks(self):
        mixed = rows(95)                                                                                # 80 seconds from 15 on; their numbers in a scrambled order, on two subjects
        for r in mixed: k = (r['n']*37) % 95; r['raw_top'] = k % 2; r['p'] = [k/100, ((k*53) % 95)/100, 0, 0, 0]   # the two subjects' numbers in different orders
        live = figure.keep(mixed, lambda r: False)[0]; ranked, chosen = figure.picks(live)
        by_number = sorted(live, key=lambda r: r['p'][r['raw_top']])                                    # the order worked out here, not taken from picks()
        self.assertEqual([r['n'] for r in chosen], [by_number[i]['n'] for i in (5, 15, 25, 35, 45, 55, 65, 75)])
        self.assertEqual([r['q'] for r in chosen], sorted(r['q'] for r in chosen))                      # least legible first
        with self.assertRaises(SystemExit): figure.picks(live[:7])
        fluid = [dict(r, raw_top=figure.FLUID) for r in rows(95)]; live = figure.keep(fluid, lambda r: False)[0]
        with self.assertRaises(SystemExit): figure.picks(live)                                          # a frame read as fluid has no subject to rank
    def test_page(self):
        self.assertEqual(figure.extra('?spring=/feed/&solo&reservoir=off&h_run=a&h_secs=387'), [])      # what every recording sets
        names = figure.extra('?spring=/feed/&solo&sink&camera&key=NOT_FOR_PRINT&h_cad=4.5&bloom=0'); self.assertEqual(names, ['bloom', 'camera', 'h_cad', 'key', 'sink'])
        self.assertNotIn('NOT_FOR_PRINT', ' '.join(names))                                              # a value never reaches the message or the paper
        one, all_ = dict(cut=40, rest=False), dict(cut=40, rest=True)
        self.assertEqual((figure.black_note(dict(cut=None, rest=False)), 'black from' in figure.black_note(one), 'black from' in figure.black_note(all_)), ('', False, True))
    def test_stills(self):
        self.assertEqual(figure.still('a_run', {'n': 47}), 'basin_clip_a_run_c0047.webp')
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 's.webp'); self.assertFalse(figure.held(f, b'one')); open(f, 'wb').write(b'one')
            self.assertEqual((figure.held(f, b'one'), figure.held(f, b'two')), (False, True))          # the same picture again is fine; another one under its name is not
    def test_paper(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'p.html'); open(f, 'w').write('head <!-- a -->\nold\n<!-- /a --> foot')
            figure.put(f, '<!-- a -->\n', '\n<!-- /a -->', 'new'); self.assertEqual(open(f).read(), 'head <!-- a -->\nnew\n<!-- /a --> foot')
            for a, b in (('<!-- a -->\n', '\n<!-- gone -->'), ('<!-- gone -->', '\n<!-- /a -->'), ('\n<!-- /a -->', '<!-- a -->\n')):
                with self.assertRaises(SystemExit): figure.put(f, a, b, 'lost')
            self.assertEqual((open(f).read(), os.listdir(d)), ('head <!-- a -->\nnew\n<!-- /a --> foot', ['p.html']))
if __name__ == '__main__': unittest.main()
