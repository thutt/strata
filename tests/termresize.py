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

"""A new window size that arrives while a frame is being drawn (W122): the
screen must not stay empty.  The signal of the size can arrive at any time;
when it came before the frame was presented, the program took the new size,
presented empty buffers and did not tell the screen code to draw again, so
the screen stayed empty until a key was pressed.  A debug build has a hook
(STRATA_TEST_WINCH_FILE, src/term.c) with which the program sets the size of
its terminal while it draws, so that the test does not depend on timing; a
release build has no hook and only the stress run is made.  The stress run
changes the size of a real terminal many times with the F12 menu open.

    STRATA_BUILD_DIR=... python3 -I -B tests/termresize.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

here = os.path.dirname(os.path.abspath(__file__))
build = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(build, 'term', 'stred'))
helpf = os.environ.get('STRATA_HELP', os.path.join(build, 'strata.hlp'))
sample = os.environ.get('DOCSRC', os.path.join(here, 'samples'))
if not os.path.exists(stred):
    print('SKIP: build the programs first')
    sys.exit(0)
fails = 0
tmp = tempfile.mkdtemp(prefix='termresize')
doc = os.path.join(tmp, 'work.doc')
shutil.copy(os.path.join(sample, 'plan-title-table.doc'), doc)
debug = os.environ.get('STRATA_BUILD_TYPE', 'debug' if '/debug' in build
                       else '') == 'debug'
ITERATIONS = 24


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def run(steps, hook=False):
    env = {'STRATA_HOME': os.path.join(tmp, 'home'), 'LANG': 'en_US.UTF-8'}

    if hook:
        env['STRATA_TEST_WINCH_FILE'] = os.path.join(tmp, 'winch')

    os.makedirs(env['STRATA_HOME'], exist_ok=True)

    return tui.session([stred, doc, '-H', helpf], ['wait'] + steps, env=env)


def menu_ok(screen, rows):
    lines = screen.split('\n')

    return (len(lines) == rows and lines[0].startswith('File Global Edit')
            and 'F1: Help' in lines[rows - 2])


# ---- the size arrives while the frame is drawn (debug build) ----
if debug:
    d = run(['F12', 'sizehook:40,80', 'RIGHT', 'sizewait', 'show'],
            hook=True)
    check('hook: the open menu bar is drawn again at the new size (40 rows) '
          'and the screen is not empty', menu_ok(d[0], 40), d[0])
    d = run(['F12', 'sizehook:15,80', 'RIGHT', 'sizewait', 'show'],
            hook=True)
    check('hook: a smaller size (15 rows) is drawn with the menu bar',
          d[0].split('\n')[0].startswith('File Global Edit') and
          len(d[0].split('\n')) == 15, d[0])
    d = run(['sizehook:35,80', 'DOWN', 'sizewait', 'show'], hook=True)
    check('hook: the edit screen is drawn again at the new size (35 rows)',
          len(d[0].split('\n')) == 35 and 'Orchard Plan' in d[0] and
          'F1: Help' in d[0].split('\n')[33], d[0])
    d = run(['F12', 'ENTER', 'RIGHT', 'ENTER', 'wait', 'sizehook:40,80',
             'DOWN', 'sizewait', 'show'], hook=True)
    check('hook: a dialog that is open (Retrieve File) is drawn again at the '
          'new size', 'Retrieve File' in d[0] and
          len(d[0].split('\n')) == 40, d[0])
else:
    print('SKIP: the hook is in the debug build only')

# ---- the stress run: the real signal, many sizes, the menu open ----
steps = ['F12']
sizes = []
for i in range(ITERATIONS):
    rows = 20 + (i * 7) % 21
    sizes.append(rows)
    steps += ['size:%d,80' % rows, 'show']
d = run(steps)
bad = [(r, i) for i, r in enumerate(sizes) if not menu_ok(d[i], r)]
check('stress: %d changes of size with the menu open, each screen is '
      'drawn with the menu bar' % ITERATIONS, not bad,
      (bad[:3], d[bad[0][1]] if bad else ''))

shutil.rmtree(tmp, ignore_errors=True)
print('termresize: %d failures' % fails)
sys.exit(1 if fails else 0)
