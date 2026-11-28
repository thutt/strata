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

"""The end of line mark and the tab mark in the UTF-8 mode of the terminal.

    STRED=... STRATA_HELP=... python3 -I -B tests/utf8marks.py

Several monospace fonts have no glyph for the triangles U+25C4 and U+25BA and
draw a box.  In the UTF-8 mode the Editor writes the angle quotation marks
U+00AB and U+00BB for the two marks, characters that every monospace font
that was checked has.  The test opens a document with tabs in the pty of
tests/tui.py, in the UTF-8 mode, and checks the bytes that were written: the
quotation marks are there and the triangles are not.  In the VT100 mode the
look-alikes '<' and '>' are written, as before."""
import sys as _s; _s.dont_write_bytecode = True
import os, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
build = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(build, 'term', 'stred'))
helpf = os.environ.get('STRATA_HELP', os.path.join(build, 'strata.hlp'))
sample = os.path.join(root, 'tests', 'samples', 'letter-tabs.doc')
if not (os.path.exists(stred) and os.path.exists(sample)):
    print('SKIP: build the programs first')
    sys.exit(0)
fails = 0
tmp = tempfile.mkdtemp(prefix='u8m')
doc = os.path.join(tmp, 'letter-tabs.doc')
shutil.copy(sample, doc)


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)[-400:]))
    fails += 0 if cond else 1


def raw_of(charset):
    home = tempfile.mkdtemp(prefix='home')
    os.chmod(home, 0o700)
    with open(os.path.join(home, 'config'), 'w') as f:
        f.write('terminal_charset=%s\n' % charset)
    os.chmod(os.path.join(home, 'config'), 0o600)
    env = {'STRATA_HOME': home, 'LANG': 'C.UTF-8', 'LC_ALL': None,
           'STRATA_ASCII': None, 'TERM': 'xterm'}
    out = tui.session([stred, '-H', helpf, doc],
                      ['waitfor:Page', 'rawbytes'], env=env)
    return eval(out[0])


utf = raw_of('utf8')
check('UTF-8 mode: the quotation marks are written',
      b'\xc2\xab' in utf and b'\xc2\xbb' in utf)
check('UTF-8 mode: the end of line triangle is not written',
      b'\xe2\x97\x84' not in utf)
check('UTF-8 mode: the tab triangle is not written',
      b'\xe2\x96\xba' not in utf)

vt = raw_of('vt100')
check('VT100 mode: no UTF-8 mark is written',
      b'\xc2\xab' not in vt and b'\xc2\xbb' not in vt and
      b'\xe2\x97\x84' not in vt and b'\xe2\x96\xba' not in vt)

print('FAILED' if fails else 'PASSED')
sys.exit(1 if fails else 0)
