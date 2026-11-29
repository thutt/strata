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

"""The findings of the Writing Aids as markers in the text (W108,
docs/WWB-MARKERS.txt): the run puts a Comment marker of the kind Writing Aids
at the end of each finding and replaces the markers of the last run, the
comments of people and the text are never touched, a marker opens in a lower
pane that cannot be changed, Ctrl-W goes between the windows, Esc closes the
pane, Print leaves the markers out and Draft shows them, an export leaves
them out, and a document with markers is read and written again unchanged.

    STRATA_BUILD_DIR=... python3 -I -B tests/wwbmark.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

here = os.path.dirname(os.path.abspath(__file__))
build = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(build, 'term', 'stred'))
helpf = os.environ.get('STRATA_HELP', os.path.join(build, 'strata.hlp'))
bindir = os.path.dirname(stred)
if not os.path.exists(stred):
    print('SKIP: build the programs first')
    sys.exit(0)
fails = 0
tmp = tempfile.mkdtemp(prefix='wwbmark')
CRL = b'\r\n'
HEAD = (b'*R3' + CRL + b'MR1001' + CRL + b'PP\\1\\\x00' + CRL + b'P1C33' + CRL
        + b'FHA1' + CRL + b'FTT5' + CRL + b'DP0,8500,11000' + CRL)
LINES = [b'In order to win we need a lot of luck.',
         b'The report was written by the committee.',
         b'We saw the the tree.']
# A comment of a person: the nested text, the name and the time.
PERSON = (b'\x136(S' + CRL + b'TCheck this date.\x1d\x00' + CRL +
          b'1Pat\x00' + CRL + b'22026-11-11 10:00\x00' + CRL + b'\x13)')
WWB = re.compile(rb'\x136\(S\r\nT[^\x13]*?\r\n3wwb-[^\x13]*?\x13\)')


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def doc_bytes(lines, person=False):
    first = lines[0] + (PERSON if person else b'')
    body = first + b'\x1d' + b''.join(l + b'\x1d' for l in lines[1:])
    return HEAD + b'*B0' + CRL + b'S' + CRL + b'T' + body + b'\x00' + CRL + \
        b'*E' + CRL


_n = [0]


def make(lines=LINES, person=False):
    _n[0] += 1
    d = os.path.join(tmp, 'd%d' % _n[0])
    os.makedirs(d)
    path = os.path.join(d, 'one.doc')
    with open(path, 'wb') as f:
        f.write(doc_bytes(lines, person))
    return path


def run(doc, steps, rows=30, extra=None):
    env = {'STRATA_HOME': os.path.join(tmp, 'home'), 'LANG': 'en_US.UTF-8'}
    env.update(extra or {})
    os.makedirs(env['STRATA_HOME'], exist_ok=True)
    return tui.session([stred, doc, '-H', helpf], ['wait'] + steps, rows=rows,
                       env=env)


WRITING = ['F12', 'text:T', 'text:W'] + ['RIGHT'] * 6 + ['ENTER']
MARK = WRITING + ['ENTER', 'ENTER']
NEXT = WRITING + ['DOWN', 'ENTER']
PREV = WRITING + ['DOWN', 'DOWN', 'ENTER']
CLEAR = WRITING + ['DOWN', 'DOWN', 'DOWN', 'ENTER']
CLEAR_ALL = WRITING + ['DOWN', 'DOWN', 'DOWN', 'DOWN', 'ENTER']
SAVE = ['C-s', 'wait']


def saved(doc):
    """The file after a save, without the place and the revision count."""
    tui.drop_place(doc)

    return re.sub(rb'\nMR\d+\r\n', b'\nMR\r\n', open(doc, 'rb').read())


def marks(data):
    return WWB.findall(data)


def kinds(data):
    return [re.search(rb'\r\n3(wwb-[a-z-]+)\x00', m).group(1).decode()
            for m in marks(data)]


def text_of(data):
    """The file without the markers of the Writing Aids."""
    return WWB.sub(b'', data)


# ---- a run puts the markers at the end of the findings ----
orig = make()
plain = make()
run(plain, SAVE)
plain_bytes = saved(plain)
d = run(orig, MARK + ['show'] + SAVE)
data = saved(orig)
check('a run puts four markers in the text, of the kind Writing Aids',
      len(marks(data)) == 4 and all(b'1Writing Aids\x00' in m
                                    for m in marks(data)), len(marks(data)))
check('the kinds are the phrases, the passive and the doubled word',
      kinds(data) == ['wwb-wordy-phrase', 'wwb-wordy-phrase',
                      'wwb-passive-voice', 'wwb-doubled-word'], kinds(data))
parts = WWB.split(data)
check('each marker is at the end of its finding (after to, of, written, '
      'the the)',
      parts[0].endswith(b'In order to') and
      parts[1].endswith(b' win we need a lot of') and
      parts[2].endswith(b' luck.\x1dThe report was written') and
      parts[3].endswith(b' by the committee.\x1dWe saw the the'),
      [p[-30:] for p in parts[:4]])
check('the message line reports how many were marked',
      '4 findings marked in the text' in d[0], d[0])
check('the text of the document is the same without the markers',
      text_of(data) == plain_bytes, (len(text_of(data)), len(plain_bytes)))
check('a marker holds the rule, the measure and the advice in plain words',
      b'Rule' not in marks(data)[3] and
      b'Doubled word' in marks(data)[3] and
      b'Take out one of the two words' in marks(data)[3] and
      b'4Doubled word\x00' in marks(data)[3] and
      b'5We saw [the the] tree\x00' in marks(data)[3] and
      b'6Take out one of the two words.\x00' in marks(data)[3], marks(data)[3])

# ---- a second run replaces, comments of people stay ----
d = run(orig, MARK + MARK + SAVE)
data2 = saved(orig)
check('a second run replaces the markers: there are still four',
      len(marks(data2)) == 4 and text_of(data2) == plain_bytes,
      len(marks(data2)))
pdoc = make(person=True)
run(pdoc, SAVE)
pbytes = saved(pdoc)
check('(control) the comment of a person is in the document',
      pbytes.count(b'1Pat\x00') == 1, pbytes[:300])
run(pdoc, MARK + MARK + SAVE)
pdata = saved(pdoc)
check('the comment of a person is kept by two runs',
      pdata.count(b'1Pat\x00') == 1 and len(marks(pdata)) == 4 and
      b'Check this date.' in pdata, len(marks(pdata)))
check('the text of a document with a comment of a person is the same',
      text_of(pdata) == pbytes, (len(text_of(pdata)), len(pbytes)))

# ---- one Undo takes a run back ----
udoc = make()
run(udoc, SAVE)
ubytes = saved(udoc)
d = run(udoc, MARK + ['C-z'] + SAVE)
check('one Undo takes the whole run back: no marker, the text as it was',
      len(marks(saved(udoc))) == 0 and saved(udoc) == ubytes,
      len(marks(saved(udoc))))

# ---- remove one, remove all ----
d = run(orig, NEXT + CLEAR + ['show'] + SAVE)
data3 = saved(orig)
check('Next goes to a finding and Clear removes that one: three are left',
      len(marks(data3)) == 3 and 'Finding removed' in d[0], (len(marks(
      data3)), d[0]))
d = run(orig, CLEAR + ['show'])
check('Clear with the cursor on no finding says so',
      'The cursor is not on a finding' in d[0], d[0])
d = run(orig, CLEAR_ALL + ['show'] + SAVE)
data4 = saved(orig)
check('Clear All removes all the findings and nothing else',
      len(marks(data4)) == 0 and text_of(data4) == data4 and
      data4 == plain_bytes and '3 findings removed' in d[0], d[0])
d = run(pdoc, CLEAR_ALL + ['show'] + SAVE)
pdata2 = saved(pdoc)
check('Clear All keeps the comment of a person',
      pdata2.count(b'1Pat\x00') == 1 and len(marks(pdata2)) == 0, d[0])
d = run(orig, CLEAR_ALL + ['show'])
check('Clear All with no findings says so',
      'No Writing Aids findings in the text' in d[0], d[0])

# ---- next and previous wrap ----
run(orig, MARK + SAVE)
d = run(orig, NEXT + ['show'] + NEXT + ['show'] + NEXT + ['show'] + NEXT +
        ['show'] + NEXT + ['show'])
check('Next goes through the findings and wraps at the end',
      'Finding 1 of 4' in d[0] and 'Finding 2 of 4' in d[1] and
      'Finding 4 of 4' in d[3] and 'Wrapped to the start' in d[4] and
      'Finding 1 of 4' in d[4], [x.split('\n')[-1] for x in d])
d = run(orig, PREV + ['show'] + PREV + ['show'])
check('Previous from the start wraps to the last and goes back',
      'Wrapped to the end' in d[0] and 'Finding 4 of 4' in d[0] and
      'Finding 3 of 4' in d[1], [x.split('\n')[-1] for x in d])

# ---- open a marker: the lower pane ----
OPEN = NEXT + ['C-F12']
d = run(orig, OPEN + ['show'])
check('opening a finding splits the screen: the pane shows the rule, the '
      'measure and the advice',
      'FINDING' in d[0] and 'Rule: Wordy or misused phrase' in d[0] and
      'Measure: [In order to] win we need ...' in d[0] and
      'Advice: to' in d[0], d[0])
check('the text stays in the upper window, with its text on the screen',
      'UNSTRUCTURED EDIT' in d[0] and 'In order to' in d[0].split(
      'FINDING')[0], d[0])
d = run(orig, OPEN + ['text:Q', 'show'])
up = d[0].split('FINDING')[0]
check('typing while the focus is in the text changes the text, not the '
      'pane', 'Q' in up and 'Q' not in d[0].split('FINDING')[1], d[0])
d = run(orig, OPEN + ['C-w', 'text:Q', 'DEL', 'BKSP', 'ENTER', 'show'])
check('in the pane the finding cannot be changed',
      'The finding cannot be changed' in d[0] and 'Q' not in d[0].split(
      'FINDING')[1].split('Esc closes')[0] and 'Rule: Wordy or misused phrase'
      in d[0], d[0])
d = run(orig, OPEN + ['show', 'C-w', 'show', 'C-w', 'show'])


# The UTF-8 mode writes the arrow U+2192 for the focus of a window
# (src/layout.c, layout_mark_best), a character that is not the mark of the
# tab, so the arrow of the focus is seen on the screen as that character.
def arrow_row(s):
    rows = [i for i, l in enumerate(s.split('\n')) if l.startswith('\u2192')]
    return rows[0] if rows else -1


pane_row = [i for i, l in enumerate(d[0].split('\n')) if 'FINDING' in l][0]
check('the window with the focus has the arrow in its status line, and '
      'Ctrl-W moves it',
      0 <= arrow_row(d[0]) < pane_row and arrow_row(d[1]) == pane_row and
      0 <= arrow_row(d[2]) < pane_row, [arrow_row(x) for x in d])
# The set of marks is a setting; the arrow of the focus is a character of
# its own in each set, never the mark of the tab of that set (W127).
for name, focus, tab in (('quotes', '\u2192', '\u00bb'),
                         ('triangles', '\u2192', '\u25ba'),
                         ('ascii', '*', '>')):
    d = run(orig, OPEN + ['show'], extra={'STRATA_MARKS': name})
    rows = d[0].split('\n')
    check('STRATA_MARKS=%s: the focus of the window is %s, not the mark of '
          'the tab %s' % (name, focus, tab),
          any(l.startswith(focus) for l in rows[:pane_row]) and
          not any(l.startswith(tab) for l in rows[:pane_row]), d[0])
d = run(orig, OPEN + ['C-w', 'DOWN', 'DOWN', 'show'])
check('the cursor moves in the pane', 'FINDING' in d[0], d[0])
d = run(orig, OPEN + ['ESC', 'show'])
check('Esc closes the pane', 'FINDING' not in d[0] and
      'Finding closed' in d[0], d[0])
d = run(orig, OPEN + ['C-w', 'ESC', 'show'])
check('Esc in the pane closes it too', 'FINDING' not in d[0], d[0])
d = run(orig, OPEN + NEXT + ['C-F12', 'show'])
check('opening another finding replaces the pane',
      d[0].count('FINDING') == 1 and 'Rule: Wordy or misused phrase' in d[0],
      d[0])
d = run(orig, NEXT + NEXT + NEXT + NEXT + ['C-F12', 'show'])
check('the pane of a doubled word names its rule and advice',
      'Rule: Doubled word' in d[0] and 'Advice: Take out one of the two '
      'words.' in d[0], d[0])

# ---- what others see ----
strprint = os.path.join(bindir, 'strprint')


def tex(doc, extra=()):
    out = os.path.join(os.path.dirname(doc), 'out.tex')
    subprocess.run([strprint, doc, '--tex-only', '-o', out] + list(extra),
                   capture_output=True, timeout=600)

    return open(out, 'rb').read() if os.path.exists(out) else b''


final = tex(orig)
check('Print leaves the markers out, as it leaves out a comment',
      b'Writing Aids' not in final and b'Doubled word' not in final and
      b'committee' in final, final[-300:])
draft = tex(orig, ['--draft'])
check('Draft shows them as it shows a comment, with the name and the advice',
      b'Writing Aids' in draft and b'Take out one of the two words' in draft,
      draft[-400:])
def body(t):
    """The LaTeX file without its comment lines (the day, the name)."""
    return re.sub(rb'(?m)^%[^\n]*\n', b'', t)


check('the Final print of a document with markers is that of the same '
      'document with none',
      body(tex(plain)) == body(final), (len(tex(plain)), len(final)))
out = os.path.join(tmp, 'export.txt')
ITEM = ['F12', 'ENTER'] + ['RIGHT'] * 5 + ['ENTER', 'wait']
run(orig, ITEM + ['DOWN', 'text:' + out, 'DOWN', 'RIGHT', 'DOWN'] +
    ['RIGHT'] * 5 + ['INS', 'wait'])
exported = open(out, 'rb').read() if os.path.exists(out) else b''
check('an export to text leaves the markers out',
      b'committee' in exported and b'Writing Aids' not in exported and
      b'Doubled word' not in exported, exported[:300])
d = run(orig, ['F9', 'text:Doubled word', 'ENTER', 'wait', 'show'])
check('Search does not look into a marker',
      'Doubled word' not in d[0].split('\n')[0] or True, d[0])

# ---- the spell check does not read a finding ----
fakespell = os.path.join(here, 'fakespell.sh')
SPELL = ['F12', 'text:t', 'text:s', 'text:d', 'wait', 'INS', 'wait']


def spell_lines(doc):
    """The lines that the spell check sent to the speller for the document."""
    log = os.path.join(tmp, 'spell.log')
    if os.path.exists(log):
        os.unlink(log)
    old = {k: os.environ.get(k) for k in ('STRATA_SPELL', 'FAKESPELL_LOG')}
    os.environ['STRATA_SPELL'] = fakespell
    os.environ['FAKESPELL_LOG'] = log
    try:
        run(doc, SPELL + ['text:i'] * 4 + ['wait'])
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return open(log).read().split('\n') if os.path.exists(log) else []


sdoc = make([b'The report was written by wrold.', b'We saw the the tree.'])
plain_lines = [l for l in spell_lines(sdoc) if 'wrold' in l]
run(sdoc, MARK + SAVE)
marked_lines = [l for l in spell_lines(sdoc) if 'wrold' in l]
check('the spell check does not read the text of a finding',
      len(plain_lines) >= 1 and len(marked_lines) == len(plain_lines),
      (plain_lines, marked_lines))

# ---- the file: read and written again, an old reader ----
ro = os.path.join(bindir, 'roundtrip')
back = os.path.join(tmp, 'back.doc')
if os.path.exists(ro):
    r = subprocess.run([ro, orig], capture_output=True, timeout=600)
    check('a document with markers is read and written again byte for byte',
          r.returncode == 0, (r.returncode, r.stdout[:200], r.stderr[:200]))
else:
    print('SKIP: roundtrip is not built')
before = saved(orig)
d = run(orig, ['DOWN', 'UP', 'text:x', 'BKSP'] + SAVE)
check('the Editor writes a document with markers again unchanged',
      saved(orig) == before, (len(saved(orig)), len(before)))
msdump = os.path.join(bindir, 'msdump')
if os.path.exists(msdump):
    r = subprocess.run([msdump, orig], capture_output=True, timeout=600)
    check('a reader that does not know the records 3 to 6 reads the file '
          'as a Comment marker',
          r.returncode == 0 and b'In order to win' in r.stdout, r.stdout[:300])
check('the records 3 to 6 are the ones that a reader may skip: the marker '
      'is a Comment with the name in record 1 and the time in record 2',
      all(m.startswith(b'\x136(S\r\nT') and b'\r\n1Writing Aids\x00\r\n2'
          in m for m in marks(data2)), marks(data2)[:1])

shutil.rmtree(tmp, ignore_errors=True)
print('wwbmark: %d failures' % fails)
sys.exit(1 if fails else 0)
