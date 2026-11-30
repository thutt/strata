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

"""The strip below the lines in the X11 window (worklist W108, tried in the
window of the Editor): a window manager that ignores the size hints of the
program (a tiling window manager does) gives a height that is not a whole
number of lines.  The window is never cleared by the server, so the strip
below the last line kept what was drawn there before the window was made
smaller: a part of a line.  The program now paints the strips that the
picture does not cover with the ground color, after each change of the size
and after each exposure.  The test makes the window smaller and larger with
xdotool, to heights that are not a multiple of the line height, with the
text of a long document on the screen, and requires every pixel of the strip
to have the ground color.  The Editor runs under Xvfb and the test waits for
the redraw that follows each change of the size.

    STRATA_BUILD_DIR=... python3 -I -B tests/xresizestrip.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xdrive

x = xdrive.Drive()
SAMPLE = os.path.join(xdrive.ROOT, 'manual', 'samples', 'writing.doc')
doc = os.path.join(x.tmp, 'writing.doc')
shutil.copy(SAMPLE, doc)


def strip_pixels(w, rows, chh, height, width):
    """The pixels of the strip below the last line of the window."""
    points = [(px, py) for py in range(rows * chh, height)
              for px in range(0, width, 3)]

    return x.pixels(w, points)


try:
    x.start([os.path.join(xdrive.BINDIR, 'stred'), '-H', xdrive.HELP, doc])
    w = x.window()
    cols, rows, cw, chh = x.meta(x.screen())['grid']
    width = cols * cw

    # The ground color is that of the blank end of a line of text.
    ground = x.pixel(w, width - 1, 4 * chh + chh // 2)
    first = rows * chh
    x.check('the window starts with no strip', x.size(w)[1] == first,
            (x.size(w), first))

    # Heights that are not a multiple of the line height: smaller, larger,
    # smaller again.  Each makes a strip below the last line.
    for height in (600, 1000, 777, 601):
        want = height // chh

        def resize(height=height):
            x.xdo('windowsize', w, str(width), str(height))

        s = x.after(resize, lambda s, want=want:
                    x.meta(s).get('grid', [0, 0])[1] == want)
        got = x.meta(s).get('grid', [0, 0])[1]
        x.check('the window of %d pixels has %d lines' % (height, want),
                got == want, (got, want))
        h = x.size(w)[1]
        x.check('the window has the height that was asked for (%d)' % height,
                h == height, h)
        px = strip_pixels(w, got, chh, h, width)
        bad = [v for v in px if v != ground]
        x.check('the strip of %d pixels below the last line is the ground '
                'color (%d pixels differ)' % (h - got * chh, len(bad)),
                bad == [], '%d of %d pixels, first 0x%06x, ground 0x%06x' %
                (len(bad), len(px), bad[0] if bad else 0, ground))
finally:
    x.close()
