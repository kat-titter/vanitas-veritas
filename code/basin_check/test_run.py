#!/usr/bin/env python3
# Check of run.py that needs no Chrome, no feed and no page:   python3 code/basin_check/test_run.py
#   the stop   a page that logged "stopped: ..." ends the wait with that line; any other log line does not
import os, pathlib, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
class Alive:
    returncode = None
    def poll(self): return None
class Wait(unittest.TestCase):
    def ended(self, line, meta=False):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(run.time, 'sleep'):
            pathlib.Path(d, 'log.txt').write_text(line + '\n')
            if meta: pathlib.Path(d, 'meta.json').write_text('{}')
            run.wait('r', d, time.time() - (0 if meta or line.startswith('stopped') else 41), Alive())
    def test_stop(self):
        with self.assertRaises(SystemExit) as e: self.ended('stopped: cannot read h_hand=1,2; nothing recorded')
        self.assertEqual(str(e.exception), 'r: stopped: cannot read h_hand=1,2; nothing recorded')
        with self.assertRaises(SystemExit) as e: self.ended('timer: x')
        self.assertIn('no captures after 40 s', str(e.exception))
        self.ended('timer: x', meta=True)                                     # a finished run with a line in its log is still a finished run
if __name__ == '__main__': unittest.main()
