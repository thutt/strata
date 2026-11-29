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

"""The list of the key bindings (W27): Shift-F1 opens a panel of several
pages that names the keys of the Editor with a few words each; Up, Down,
PgUp, PgDn, Home and End move in it; Esc closes it; Shift-F1 opens it again
at the page that was left; the page is not kept when the Editor ends.  The
function keys in the list are read from the table that runs the keys
(stred --fkey-table), and the other keys are compared with the key map of
docs/KEY-MAP.txt, so that the list cannot differ from the keys.  The menu
entry Help, Keys and the entry of the Ctrl-F list do the same.

    STRATA_BUILD_DIR=... python3 -I -B tests/keylist.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
build = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(build, 'term', 'stred'))
sample = os.environ.get('DOCSRC', os.path.join(root, 'tests', 'samples'))
helpf = os.environ.get('STRATA_HELP', os.path.join(build, 'strata.hlp'))
if not os.path.exists(stred):
    print('SKIP: build the programs first')
    sys.exit(0)
fails = 0
tmp = tempfile.mkdtemp(prefix='keylist')
SHIFT_F1 = 'S-F1'


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def doc():
    path = os.path.join(tmp, 'd.doc')
    shutil.copy(os.path.join(sample, 'plan-title-table.doc'), path)
    return path


def run(steps, rows=30):
    e = {'STRATA_HOME': os.path.join(tmp, 'home'), 'LANG': 'en_US.UTF-8'}
    os.makedirs(e['STRATA_HOME'], exist_ok=True)
    return tui.session([stred, doc(), '-H', helpf], ['wait'] + steps,
                       rows=rows, env=e)


def page_of(screen):
    m = re.search(r'Page (\d+) of (\d+)', screen)
    return (int(m.group(1)), int(m.group(2))) if m else None


def lines_of(screen):
    return [' '.join(l.replace('║', ' ').split())
            for l in screen.split('\n')]


# ---- the list that the program holds, as the tests read it ----
dump = subprocess.run([stred, '--key-list'], capture_output=True,
                      text=True, timeout=600).stdout.split('\n')
dump = [l for l in dump if l]
table = [l.split('\t') for l in subprocess.run([stred, '--fkey-table'],
    capture_output=True, text=True, timeout=600).stdout.split('\n') if l]
text = '\n'.join(dump)
missing = [k for _, k in table
           if not re.search(r'^  %s +\S' % re.escape(k), text, re.M)]
check('every key of the table of function keys is a line of the list '
      '(%d keys)' % len(table), len(table) > 0 and not missing, missing)
check('the list has a line for Shift-F1 itself',
      re.search(r'^  Shift-F1 +Show the key bindings', text, re.M), text)

# The keys of the key map (docs/KEY-MAP.txt, parts 1.1, 1.3 and 1.4, which
# tests/keymap.py makes from the source) are all in the list.
km = open(os.path.join(root, 'docs', 'KEY-MAP.txt')).read()
def section(a, b):
    i = km.index(a)
    return km[i:km.index(b, i)]
keys = []
for sec in (section('1.1  Function keys', '1.2  Cursor keys'),
            section('1.3  Control keys', '1.5  Other keys')):
    for l in sec.split('\n'):
        m = re.match(r'^  ((?:Ctrl|Alt|Shift|F|Enter)[^ ].*?)  +\S', l)
        if m and not l.startswith('  Key ') and not l.startswith(
                '  F10 and'):
            keys += [k.strip() for k in m.group(1).split(', ')]
alts = [k for k in keys if k not in ('Alt-letter', 'Ctrl-Shift-Space') and
        not k.startswith('Alt-1')]
miss = [k for k in alts if k not in text and
        not any(k in l for l in dump)]
check('every key of the key map of the Editor is in the list (%d keys)' %
      len(alts), len(alts) > 40 and not miss, miss)

# ---- the panel: open, pages, close, open again ----
d = run([SHIFT_F1, 'show'])
check('Shift-F1 opens the panel Key bindings with the function keys',
      'Key bindings' in d[0] and 'Function keys' in d[0] and
      'Help (the screen or the field)' in d[0] and
      page_of(d[0]) and page_of(d[0])[0] == 1, d[0])
pages = page_of(d[0])
check('the panel has more than one page', pages and pages[1] > 1, d[0])
d = run([SHIFT_F1, 'PGDN', 'show', 'PGDN', 'show', 'PGUP', 'show'])
p = [page_of(s) for s in d]
check('PgDn goes to the next page and PgUp back',
      p[0] and p[1] and p[2] and p[0][0] == 2 and p[1][0] == 3 and
      p[2][0] == 2, p)
check('the second page shows other keys than the first',
      'Help (the screen or the field)' not in d[0] and
      'Function keys with' in d[0], d[0])
d = run([SHIFT_F1, 'END', 'show', 'HOME', 'show'])
last = page_of(d[0])
check('End shows the last page and its last line, Home the first',
      last and last[0] == last[1] and 'Ctrl-Shift-Space' in d[0] and
      page_of(d[1])[0] == 1, [page_of(s) for s in d])
d = run([SHIFT_F1, 'DOWN', 'show', 'UP', 'show'])
check('Down moves one line and Up back',
      not re.search('║ Function keys +║', d[0]) and
      re.search('║ Function keys +║', d[1]) is not None, d)
d = run([SHIFT_F1, 'PGDN', 'ESC', 'show'])
check('Esc closes the panel and the document is shown again',
      'Key bindings' not in d[0] and 'Orchard' in d[0], d[0])
d = run([SHIFT_F1, 'ENTER', 'show'])
check('Enter closes the panel too', 'Key bindings' not in d[0], d[0])

# The same page: leave from page 3, open again.
d = run([SHIFT_F1, 'PGDN', 'PGDN', 'show', 'ESC', SHIFT_F1, 'show'])
p = [page_of(s) for s in d]
check('Shift-F1 after Esc returns to the page that was left (page 3)',
      p[0] and p[1] and p[0][0] == 3 and p[1][0] == 3 and
      lines_of(d[0]) == lines_of(d[1]), p)
d = run([SHIFT_F1, 'PGDN', 'ESC', 'text:xyz', SHIFT_F1, 'show'])
check('the page is kept after the document was edited in between',
      page_of(d[0]) and page_of(d[0])[0] == 2, d[0])

# Not kept when the program ends: a new Editor starts at page 1.
d = run([SHIFT_F1, 'PGDN', 'PGDN', 'ESC'])
d = run([SHIFT_F1, 'show'])
check('a new Editor shows the first page (the page is not saved)',
      page_of(d[0]) and page_of(d[0])[0] == 1, d[0])

# A small window: the panel fits it, pages are shorter.
d = run([SHIFT_F1, 'show'], rows=14)
check('a screen of 14 rows shows the panel inside it',
      page_of(d[0]) and page_of(d[0])[1] > pages[1] and
      len(d[0].split('\n')) <= 14, d[0])

# ---- other ways to the panel ----
d = run(['F12', 'text:H', 'RIGHT', 'show', 'ENTER', 'show'])
check('Help, Keys in the F12 menu opens the panel',
      'Keys' in d[0] and 'List the key bindings [Shift-F1]' in d[0] and
      'Key bindings' in d[1], d)
d = run(['bytes:' + b'\x1b[1;2P'.hex(), 'show'])
check('the sequence of xterm and tmux for Shift-F1 opens the panel',
      'Key bindings' in d[0], d[0])
d = run(['bytes:' + b'\x1b[25~'.hex(), 'show'])
check('the sequence of the console and rxvt for Shift-F1 opens the panel',
      'Key bindings' in d[0], d[0])
d = run(['C-f'] + ['DOWN'] * 31 + ['show', 'ENTER', 'show'])
check('the Ctrl-F list has Keys (Shift-F1) and Enter on it opens the panel',
      'Keys (Shift-F1)' in d[0] and 'Key bindings' in d[1], d)
d = run(['F1', 'show', 'ESC'])
check('F1 is still the Help', 'Key bindings' not in d[0], d[0])
d = run([SHIFT_F1, 'F1', 'show'])
check('F1 in the panel shows a help topic about the panel',
      'Key Bindings' in d[0] or 'Key bindings' in d[0] and
      'opens it again' in ' '.join(lines_of(d[0])), d[0])

# ---- the key strip: holding Shift names the key ----
d = run(['show'], rows=25)
check('the key strip with no Shift is as before',
      'F1: Help' in d[0], d[0])

print('keylist: %d failures' % fails)
sys.exit(1 if fails else 0)
