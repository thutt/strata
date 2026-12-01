#!/usr/bin/env python3
# Strata is free software: you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free
# Software Foundation, either version 3 of the License, or (at your option)
# any later version.
#
# Strata is distributed in the hope that it will be useful, but WITHOUT ANY
# WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
# FOR A PARTICULAR PURPOSE.  See the GNU General Public License for more
# details.
#
# You should have received a copy of the GNU General Public License along
# with Strata.  If not, see <https://www.gnu.org/licenses/>.
# Copyright (c) 2026 Logic Magicians Software

"""The waits of the terminal driver tests/tui.py end at an event, not at a
short limit (worklist W118).  Two stand-ins for a program: one that draws its
text 25 seconds after its start (a loaded machine is that late with a screen
that LaTeX has to make), and one that starts a job of 6 seconds as a child.
The step waitfor must wait for the text, and the step idle must wait for the
child to end.

    python3 -I -B tests/tuiwait.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import tui

fails = 0
CHILD_SLEEPS = r'''
import os, subprocess, sys, time, tty
tty.setraw(0)
sys.stdout.write("\x1b[2J\x1b[Hready")
sys.stdout.flush()
os.read(0, 1)
c = subprocess.Popen(["sleep", "6"])
time.sleep(1)
sys.stdout.write("\x1b[2J\x1b[Hjob started")
sys.stdout.flush()
c.wait()
sys.stdout.write("\x1b[2J\x1b[Hjob ended")
sys.stdout.flush()
time.sleep(60)
'''
ENDS_LATE = r'''
import sys, time
time.sleep(4.0)
sys.exit(5)
'''
LATE = r'''
import sys, time
time.sleep(25.0)
sys.stdout.write("\x1b[2J\x1b[HARRIVED")
sys.stdout.flush()
time.sleep(60)
'''


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
          + str(extra)))
    fails += 0 if cond else 1


d = tui.session([sys.executable, '-I', '-B', '-c', LATE],
                ['waitfor:ARRIVED', 'show'])
check('waitfor waits for a text that comes after 25 seconds',
      'ARRIVED' in d[0], d[0][:200])
d = tui.session([sys.executable, '-I', '-B', '-c', CHILD_SLEEPS],
                ['waitfor:ready', 'text:x', 'waitfor:job started', 'idle',
                 'show'])
check('idle waits for the child of the program (a job of 6 seconds)',
      'job ended' in d[0], d[0][:200])
d, st = tui.session([sys.executable, '-I', '-B', '-c', ENDS_LATE],
                    ['exit', 'show'], status=True)
rc = os.waitstatus_to_exitcode(st) if st is not None else None
check('exit waits for a program that ends 4 seconds after its start',
      rc == 5, rc)
print('tuiwait: %d failures' % fails)
sys.exit(1 if fails else 0)
