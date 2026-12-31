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

"""The Print Document panel of the X11 Editor: the test opens the panel from
the Manager menu, chooses the File only printer, and starts the print.  The
run must end with a PDF file of the document beside its source, and the
panel must show the message of the pages that were shipped.  The Editor runs
under Xvfb, and the test waits for the text of the screen, never for a fixed
time.

    STRATA_BUILD_DIR=... python3 -I -B tests/xprintpanel.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xdrive

x = xdrive.Drive()
SAMPLE = os.path.join(xdrive.ROOT, 'manual', 'samples', 'writing.doc')
doc = os.path.join(x.tmp, 'writing.doc')
pdf = os.path.join(x.tmp, 'writing.pdf')
shutil.copy(SAMPLE, doc)

try:
    x.start([os.path.join(xdrive.BINDIR, 'stred'), '-H', xdrive.HELP, doc])
    w = x.window()
    x.wait(lambda s: 'Print' in s or len(s) > 0)

    # The Manager menu, then Print Document (the same keys as the terminal).
    x.key(w, 'F12')
    x.type(w, 'P')
    x.key(w, 'Right')
    x.key(w, 'Return')
    s = x.wait(lambda s: 'Print Document' in s)
    x.check('the Print Document panel opens', 'Print Document' in s, s[:200])

    x.key(w, 'Insert')
    s = x.wait(lambda s: 'pages' in s or 'Error' in s or 'PDF' in s)
    x.check('the panel reports the pages that were shipped',
            'pages' in s, x.message(s))
    x.check('the PDF of the document is beside its source',
            os.path.exists(pdf), pdf)
    if os.path.exists(pdf):
        info = subprocess.run(['pdfinfo', pdf], capture_output=True,
                              text=True).stdout
        pages = [l for l in info.splitlines() if l.startswith('Pages:')]
        x.check('the PDF has pages', pages != [] and
                int(pages[0].split()[1]) > 0, pages)
finally:
    x.close()
print('%d failures' % x.fails)
sys.exit(1 if x.fails else 0)
