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

"""The X11 Viewer (dviview): the test makes a DVI file with latex, starts
dviview on it under Xvfb, and requires its window to be drawn: the window
must hold at least one pixel that is not the color of its corner.  The
window is found by its name, and the test waits for the window to appear,
never for a fixed time.

    STRATA_BUILD_DIR=... python3 -I -B tests/xviewer.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xdrive

x = xdrive.Drive()
tex = os.path.join(x.tmp, 'viewer.tex')
dvi = os.path.join(x.tmp, 'viewer.dvi')

with open(tex, 'w') as f:
    f.write('\\documentclass{article}\n\\begin{document}\n'
            'Viewer test line.\n\\end{document}\n')

made = subprocess.run(['latex', '-interaction=nonstopmode', '-output-directory',
                       x.tmp, tex], capture_output=True, text=True)
x.check('latex makes the DVI file', made.returncode == 0 and
        os.path.exists(dvi), made.returncode)

try:
    if os.path.exists(dvi):
        viewer = os.path.join(xdrive.BINDIR, 'dviview')
        p = subprocess.Popen([viewer, dvi], env=x.env,
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        x.procs.append(p)
        w = None
        end = time.time() + xdrive.LIMIT

        while w is None and time.time() < end:
            found = x.xdo('search', '--name', 'viewer')

            if found != '':
                w = found.split()[0]
            else:
                time.sleep(0.05)

        x.check('the Viewer window appears', w is not None, 'no window')

        if w is not None:
            size = x.size(w)
            points = [(px, py) for py in range(0, size[1], 4)
                      for px in range(0, size[0], 4)]
            colors = set(x.pixels(w, points))
            end = time.time() + xdrive.LIMIT

            while len(colors) <= 1 and time.time() < end:
                time.sleep(0.2)
                colors = set(x.pixels(w, points))
            x.check('the Viewer window is drawn (not one color)',
                    len(colors) > 1, len(colors))
finally:
    x.close()
print('%d failures' % x.fails)
sys.exit(1 if x.fails else 0)
