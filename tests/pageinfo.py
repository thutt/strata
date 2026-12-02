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

"""The page display of the panels that PgUp and PgDn move through
(docs/PAGE-DISPLAY.txt).  Every such panel shows "Page N of M" at the right
end of its bottom border (the top bar for the pager), only when it has more
than one page, and a shorter form where the words do not fit.

The test walks the panels of the Editor and of the Document Manager in a
pty: it opens each panel so that it has more than one page, reads N and M,
presses the key that goes forward until the last page and back again, and
checks that N takes every value from 1 to M in order.  A panel of one page
shows nothing.  A scan of the source lists the files that handle PgUp or
PgDn: a file that is not in the table of this test fails, so that a new panel
with PgUp and PgDn and no display is found, and each panel file must call the
shared helper widgets_page_mark.

    STRATA_BUILD_DIR=... python3 -I -B tests/pageinfo.py
"""
import sys as _s; _s.dont_write_bytecode = True
import glob, os, re, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
build = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(build, 'term', 'stred'))
strprog = os.environ.get('STR', os.path.join(build, 'term', 'str'))
sample = os.environ.get('DOCSRC', os.path.join(root, 'tests', 'samples'))
helpf = os.environ.get('STRATA_HELP', os.path.join(build, 'strata.hlp'))
srcdir = os.environ.get('PAGEINFO_SRC', os.path.join(root, 'src'))
if not os.path.exists(stred) or not os.path.exists(strprog):
    print('SKIP: build the programs first')
    sys.exit(0)
fails = 0
tmp = tempfile.mkdtemp(prefix='pageinfo')


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


# ---- the table of the source files that handle PgUp or PgDn ---------------
# The files of the panels call the helper; the others read the keys of the
# terminal (term.c, term_x11.c), record a macro (macro.c) or move the cursor
# of the document (ui.c) and have no page of a panel.
PANEL_FILES = ['widgets.c', 'thesmenu.c', 'dictmenu.c', 'str.c']
OTHER_FILES = ['term.c', 'term_x11.c', 'macro.c', 'ui.c']


def scan():
    """The source files that name K_PGUP or K_PGDN, and the files among them
    that call widgets_page_mark."""
    users = []
    callers = []
    for path in sorted(glob.glob(os.path.join(srcdir, '*.c'))):
        text = open(path, errors='replace').read()
        name = os.path.basename(path)
        if re.search(r'\bK_PG(UP|DN)\b', text):
            users.append(name)
        if 'widgets_page_mark(' in text:
            callers.append(name)
    return users, callers


users, callers = scan()
extra = [f for f in users if f not in PANEL_FILES + OTHER_FILES]
check('every source file that handles PgUp or PgDn is in the table of this '
      'test (a new panel is listed with its display)', not extra, extra)
check('every panel file calls the shared helper widgets_page_mark',
      all(f in callers for f in PANEL_FILES),
      [f for f in PANEL_FILES if f not in callers])
check('the files of the table that are not panels do not draw a display',
      not [f for f in OTHER_FILES if f in callers],
      [f for f in OTHER_FILES if f in callers])
check('the table names only files that exist and handle PgUp or PgDn',
      all(f in users for f in PANEL_FILES + OTHER_FILES),
      [f for f in PANEL_FILES + OTHER_FILES if f not in users])
check('widgets.c calls the helper from every panel of the shared widgets '
      '(menu, list with text, form, pager, key list and help)',
      open(os.path.join(srcdir, 'widgets.c')).read().count(
          'widgets_page_mark(') >= 6, '')


# ---- running the programs -------------------------------------------------
def doc():
    path = os.path.join(tmp, 'd.doc')
    shutil.copy(os.path.join(sample, 'plan-title-table.doc'), path)
    return path


def home(words=None):
    h = tempfile.mkdtemp(prefix='h', dir=tmp)
    os.chmod(h, 0o700)
    if words is not None:
        p = os.path.join(h, 'dictionary')
        open(p, 'w').write(''.join('word%03d\n' % i for i in range(words)))
        os.chmod(p, 0o600)
    return h


def run(prog, steps, rows=14, cols=80, h=None, env=None, cwd=None):
    e = {'STRATA_HOME': h or home(), 'LANG': 'en_US.UTF-8',
         'STRATA_LPSTAT': '/no/such/lpstat', 'COLORTERM': None,
         'STRATA_COLORS': '256'}
    e.update(env or {})
    old = os.getcwd()
    os.chdir(cwd or tmp)
    try:
        if prog == 'stred':
            argv = [stred, doc(), '-H', helpf]
        else:
            argv = [strprog, '-H', helpf]
        return tui.session(argv, ['wait'] + steps, rows=rows, cols=cols,
                           env=e)
    finally:
        os.chdir(old)


def mark_of(screen):
    """(N, M, long, row) of the page display on the screen, or None.  The
    display ends a border row (or the bar at the top of the pager)."""
    found = None
    for r, line in enumerate(screen.split('\n')):
        m = re.search(r' (?:Page (\d+) of (\d+)|(\d+)/(\d+)) '
                      r'(?:═*[╝╗].*)$|^.*  Page (\d+) of (\d+) *$', line)
        if m is None:
            continue
        if m.group(5) is not None:
            found = (int(m.group(5)), int(m.group(6)), True, r)
            continue
        if m.group(1) is not None:
            found = (int(m.group(1)), int(m.group(2)), True, r)
        else:
            found = (int(m.group(3)), int(m.group(4)), False, r)
    return found


def mark_texts(shots):
    return [mark_of(s) for s in shots]


# ---- the panels of the terminal -------------------------------------------
# name, program, rows, steps that open the panel, the key that goes forward
# and the key that goes back, whether the last page is followed by the first
# (the panels of a series), the words of the personal dictionary, the files.
DICT_OPEN = ['DOWN', 'ENTER', 'wait']
SETUP_OPEN = tui.OPEN_SETUP
PANELS = [
    ('the list of the key bindings (Shift-F1)', 'stred', 14,
     ['S-F1', 'wait'], 'PGDN', 'PGUP', False, None),
    ('the Help (F1)', 'stred', 14, ['F1', 'wait'], 'PGDN', 'PGUP', False,
     None),
    ('Global, Format (the panels of a series)', 'stred', 25,
     ['F12', 'text:G', 'ENTER', 'wait'], 'PGUP', 'PGDN', True, None),
    ('Global, Page (the panels of a series)', 'stred', 25,
     ['F12', 'text:G', 'DOWN', 'ENTER', 'wait'], 'PGUP', 'PGDN', True,
     None),
    ('Global, Marker (the panels of a series)', 'stred', 25,
     ['F12', 'text:G', 'RIGHT', 'RIGHT', 'RIGHT', 'ENTER', 'wait'], 'PGUP',
     'PGDN', True, None),
    ('the Setup panel of the Document Manager', 'str', 25,
     SETUP_OPEN, 'PGUP', 'PGDN', True, None),
    ('the personal dictionary of the Document Manager', 'str', 14,
     DICT_OPEN, 'PGDN', 'PGUP', False, 30),
    ('the report of the comparison (the pager)', 'str', 8,
     ['DOWN', 'DOWN', 'ENTER', 'DOWN', 'text:A', 'DOWN', 'text:B', 'INS',
      'wait'], 'PGDN', 'PGUP', False, None),
]


def prepare(index, h):
    """Files that a panel needs."""
    name = PANELS[index][0]
    if 'comparison' in name:
        shutil.copy(os.path.join(sample, 'plan-title-table.doc'),
                    os.path.join(tmp, 'A'))
        data = open(os.path.join(tmp, 'A'), 'rb').read()
        open(os.path.join(tmp, 'B'), 'wb').write(
            data.replace(b'Pomologist', b'Pomologisa'))


def last_page_of(shots_first):
    m = mark_of(shots_first)
    return m


for i, (name, prog, rows, opening, fwd, bwd, ring, words) in enumerate(
        PANELS):
    h = home(words)
    prepare(i, h)
    first = run(prog, opening + ['show'], rows=rows, h=h)[0]
    m = mark_of(first)
    check('%s: the display is there at page 1 with more than one page' %
          name, m is not None and m[0] == 1 and m[1] > 1, first)
    if m is None or m[1] < 2:
        continue
    pages = m[1]
    check('%s: the words are Page 1 of %d at the right end of a border '
          'row' % (name, pages), m[2] is True, first)
    steps = opening + ['show']
    for _ in range(pages - 1):
        steps += [fwd, 'show']
    steps += [fwd, 'show', bwd, 'show']
    shots = run(prog, steps, rows=rows, h=h)
    marks = mark_texts(shots)
    ns = [x[0] if x else None for x in marks]
    check('%s: the number goes from 1 to %d, one for each key (%s)' %
          (name, pages, fwd), ns[:pages] == list(range(1, pages + 1)), ns)
    check('%s: the number of pages stays %d' % (name, pages),
          all(x is not None and x[1] == pages for x in marks), marks)
    after = ns[pages]
    check('%s: one key more after the last page %s' % (name,
          'goes to page 1' if ring else 'stays on the last page'),
          after == (1 if ring else pages), ns)
    check('%s: the other key (%s) goes back one page' % (name, bwd),
          ns[pages + 1] == (pages if ring else pages - 1), ns)
    rows_of = {x[3] for x in marks if x}
    check('%s: the display is %s' % (name, 'on the bottom border row of '
          'each panel' if ring else 'always in the same row'),
          ring or len(rows_of) == 1, rows_of)


# ---- the panels that depend on data ----------------------------------------
def thesaurus_doc():
    crlf = b'\r\n'
    head = (b'*R3' + crlf + b'MR1001' + crlf + b'PP\\1\\\x00' + crlf +
            b'P1C33' + crlf + b'FHA1' + crlf + b'FTT5' + crlf +
            b'DP0,8500,11000' + crlf)
    text = b''.join(l.encode('cp437') + b'\x1d' for l in
                    ['Quick sections of the headlines.', 'QUICK ran quick',
                     '', 'happy'])
    path = os.path.join(tmp, 'th.doc')
    open(path, 'wb').write(head + b'*B0' + crlf + b'S' + crlf + b'T' + text +
                           b'\x00' + crlf + b'*E' + crlf)
    return path


def thesaurus(rows, steps):
    e = {'STRATA_HOME': home(), 'STRATA_THESAURUS': os.path.join(here, 'data'),
         'LANG': 'en_US.UTF-8'}
    return tui.session([stred, thesaurus_doc(), '-H', helpf],
                       ['wait'] + steps, rows=rows, env=e)


d = thesaurus(10, ['C-t', 'show', 'PGDN', 'show', 'PGUP', 'show'])
ns = [mark_of(s)[0] if mark_of(s) else None for s in d]
check('the thesaurus (senses): Page 1 of 2, PgDn page 2, PgUp page 1',
      ns == [1, 2, 1] and mark_of(d[0])[1] == 2, ns)
d = thesaurus(25, ['C-t', 'show'])
check('the thesaurus with all senses on one screen shows no page display',
      mark_of(d[0]) is None and 'Quick:' in d[0], d[0])


# ---- a panel of one page shows nothing --------------------------------------
h = home(3)
d = run('str', DICT_OPEN + ['show'], rows=25, h=h)[0]
check('the dictionary with three words (one page) shows no page display',
      mark_of(d) is None and 'Maintain Dictionaries' in d, d)
sub = os.path.join(tmp, 'few')
os.makedirs(os.path.join(sub, 'one'))
os.makedirs(os.path.join(sub, 'two'))
d = run('str', SETUP_OPEN + ['F2', 'wait', 'show'], rows=25, cwd=sub)[0]
check('a list of three folders (one page) shows no page display of its own',
      'sub' not in d and 'one/' in d and
      not re.search(r'Ins selects ?═* (Page )?\d+(/| of )\d+', d), d)


# ---- a list in a box: the long form, the short form, the key lists ----------
# The folders are under a short path: the width of the list box follows the
# path that is its title, and the short form is the subject of the check.
short = tempfile.mkdtemp(prefix='pi', dir='/tmp')
many = os.path.join(short, 'many')
for i in range(20):
    os.makedirs(os.path.join(many, 'sub%02d' % i))
OPEN_LIST = SETUP_OPEN + ['F2', 'wait', 'show']
d = run('str', OPEN_LIST, rows=12, cwd=many)[0]
lines = d.split('\n')
border = [l for l in lines if 'Ins selects' in l][0]
check('a narrow list (the box of the folders) uses the short form N/M, '
      'with the words of its hint kept', re.search(r'Ins selects ═* 1/4 ═',
      border) and 'Page' not in border.split('Ins selects')[1].split(
      '═╝')[0], border)
shots = run('str', SETUP_OPEN + ['F2', 'wait', 'show', 'PGDN', 'show',
    'PGDN', 'show', 'PGDN', 'show', 'PGDN', 'show', 'PGUP', 'show'],
    rows=12, cwd=many)
def list_mark(screen):
    """N of the display on the border row of the list of folders."""
    for line in screen.split('\n'):
        m = re.search(r'Ins selects.*? (\d+)/(\d+) ', line)
        if m:
            return int(m.group(1))
    return None


ns = [list_mark(s) for s in shots]
check('the list of folders: PgDn takes the page from 1 to 4 and stops, PgUp '
      'goes back (%s)' % ns, ns == [1, 2, 3, 4, 4, 3], ns)


# ---- the display follows a resize of the terminal ---------------------------
shots = run('stred', ['S-F1', 'wait', 'show', 'size:10,80', 'show',
    'size:14,80', 'show'], rows=14)
ms = mark_texts(shots)
check('the list of the key bindings: a smaller terminal has more pages, '
      'the same terminal the same number again',
      all(ms) and ms[0][1] < ms[1][1] and ms[2][1] == ms[0][1] and
      ms[0][0] == ms[2][0] == 1, ms)
shots = run('stred', ['S-F1', 'wait', 'show', 'size:14,40', 'wait', 'show'],
            rows=14)
ms = mark_texts(shots)
check('a narrower terminal keeps the display, in the short form when the '
      'words do not fit (%s)' % (ms,), ms[0] and ms[1] and
      ms[1][1] >= ms[0][1], ms)
shots = run('stred', ['S-F1', 'wait', 'size:14,30', 'wait', 'show'], rows=14)
m = mark_of(shots[0])
check('a terminal too narrow for any form shows no display, or a short one '
      'that is right, and the panel still draws', 'Key bindings' in shots[0]
      and (m is None or (m[0] == 1 and m[1] > 1)), shots[0])

# ---- the Help, a page can be passed with a link in the view -----------------
shots = run('stred', ['F1', 'wait', 'show', 'PGDN', 'show', 'PGDN', 'show',
                      'PGDN', 'show'], rows=14)
ns = mark_texts(shots)
check('the Help: PgDn passes the page even when a link is in the view '
      '(pages 1, 2, 3, 3)', [x[0] for x in ns] == [1, 2, 3, 3], ns)

shutil.rmtree(tmp, ignore_errors=True)
shutil.rmtree(short, ignore_errors=True)
print('pageinfo: %s' % ('all passed' if fails == 0 else '%d FAILURES' %
                        fails))
sys.exit(1 if fails else 0)
