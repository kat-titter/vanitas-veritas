#!/usr/bin/env python3
# Checks of params_figure.py with no installed package:   python3 verse/test_params_figure.py
#   the rows    the eight settings, how many values each shows, and the pick of each
#   the grids   two, each with one ringed cell, holding the number it should
import os, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import params_figure
class Params(unittest.TestCase):
    def test_rows(self):
        got = re.findall(r'aria-label="([^:"]+): tried (\d+) values; the pick is ([^"]+)\."', params_figure.build())
        self.assertEqual(got, [('dream strength', '6', '.34 to .44'), ('frames a dream', '3', '16'), ('second prompt', '2', '.08 to .25'), ('waypoint strength', '2', '.4 to .46'),
                               ('bubble size', '5', '.5'), ('the bloom opens', '3', '.5'), ('re-form rate', '4', '.05 and 1.6'), ('drain’s vortex', '4', '1')])
    def test_grids(self):
        grids = params_figure.build().split('<div class="pg">')[1:]
        self.assertEqual([re.findall(r'<span class="c[^"]*\bpk\b[^"]*"[^>]*>([^<]*)<', g) for g in grids], [['3'], ['65']])   # three subjects at .39; bloom with half-size bubbles
if __name__ == '__main__': unittest.main()
