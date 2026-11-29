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

"""The end of line mark, the tab mark and the focus mark in the UTF-8 mode of
the terminal (worklist W127).

    STRED=... STRATA_HELP=... python3 -I -B tests/utf8marks.py

Several monospace fonts have no glyph for the triangles U+25C4 and U+25BA and
draw a box.  In the UTF-8 mode the Editor writes the angle quotation marks
U+00AB and U+00BB for the two marks, characters that every monospace font
that was checked has.  The test opens a document with tabs in the pty of
tests/tui.py, in the UTF-8 mode, and checks the bytes that were written: the
quotation marks are there and the triangles are not.  The terminal cannot be
asked which font it has, so the set of marks is a setting (the setting marks of
the configuration file or the variable STRATA_MARKS): triangles, quotes (the
default) or ascii.  The arrow of the window that has the focus is a character
of its own in every set, not the mark of the tab: tests/wwbmark.py checks it,
in the screen with two windows.  In the VT100 mode the look-alikes '<' and '>' are
written, as before."""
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


def run_of(charset, marks=None, env_marks=None, cmd='rawbytes'):
    home = tempfile.mkdtemp(prefix='home')
    os.chmod(home, 0o700)
    with open(os.path.join(home, 'config'), 'w') as f:
        f.write('terminal_charset=%s\n' % charset)
        if marks is not None:
            f.write('marks=%s\n' % marks)
    os.chmod(os.path.join(home, 'config'), 0o600)
    env = {'STRATA_HOME': home, 'LANG': 'C.UTF-8', 'LC_ALL': None,
           'STRATA_ASCII': None, 'TERM': 'xterm', 'STRATA_MARKS': env_marks}
    out = tui.session([stred, '-H', helpf, doc],
                      ['waitfor:Page', cmd], env=env)
    return out[0]


def raw_of(charset, marks=None, env_marks=None):
    return eval(run_of(charset, marks, env_marks))


ARROW = b'\xe2\x86\x92'
EOLTRI = b'\xe2\x97\x84'
TABTRI = b'\xe2\x96\xba'


utf = raw_of('utf8')
check('UTF-8 mode: the quotation marks are written',
      b'\xc2\xab' in utf and b'\xc2\xbb' in utf)
check('UTF-8 mode: the end of line triangle is not written',
      b'\xe2\x97\x84' not in utf)
check('UTF-8 mode: the tab triangle is not written',
      b'\xe2\x96\xba' not in utf)

tri = raw_of('utf8', marks='triangles')
check('triangles: both triangles are written, and not the quotation marks',
      EOLTRI in tri and TABTRI in tri and b'\xc2\xab' not in tri and
      b'\xc2\xbb' not in tri)

env_tri = raw_of('utf8', env_marks='triangles')
check('STRATA_MARKS=triangles chooses the triangles',
      EOLTRI in env_tri and TABTRI in env_tri)
env_over = raw_of('utf8', marks='triangles', env_marks='quotes')
check('STRATA_MARKS decides before the setting (quotes over triangles)',
      b'\xc2\xab' in env_over and EOLTRI not in env_over)

asc = raw_of('utf8', marks='ascii')
check('ascii: no mark of UTF-8 is written (no triangle, no quotation mark, '
      'no arrow)', EOLTRI not in asc and TABTRI not in asc and
      b'\xc2\xab' not in asc and b'\xc2\xbb' not in asc and
      ARROW not in asc)

vt = raw_of('vt100')
check('VT100 mode: no UTF-8 mark is written',
      b'\xc2\xab' not in vt and b'\xc2\xbb' not in vt and
      b'\xe2\x97\x84' not in vt and b'\xe2\x96\xba' not in vt)

print('FAILED' if fails else 'PASSED')
sys.exit(1 if fails else 0)
