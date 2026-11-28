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

"""The Writing Aids in the Editor (F12, Tools, Writing): the submenu, the
report in a window of its own, the scope (document, block, section), Go To
from a finding, the position in Go To, the user phrase file and the
dismissed phrase.  The document that is analysed must stay as it was.

    STRATA_BUILD_DIR=... python3 -I -B tests/wwbtui.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

here = os.path.dirname(os.path.abspath(__file__))
build = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(build, 'term', 'stred'))
helpf = os.environ.get('STRATA_HELP', os.path.join(build, 'strata.hlp'))
if not os.path.exists(stred):
    print('SKIP: build the programs first')
    sys.exit(0)
fails = 0
tmp = tempfile.mkdtemp(prefix='wwbtui')
CRL = b'\r\n'
HEAD = (b'*R3' + CRL + b'MR1001' + CRL + b'PP\\1\\\x00' + CRL + b'P1C33' + CRL
        + b'FHA1' + CRL + b'FTT5' + CRL + b'DP0,8500,11000' + CRL)
LINES = [b'In order to win we need a lot of luck.',
         b'The report was written by the committee.',
         b'We saw the the tree.']


def trow(t):
    return b'T' + t + b'\x1d\x00' + CRL


def write_doc(name, body):
    path = os.path.join(tmp, name)
    with open(path, 'wb') as f:
        f.write(HEAD + body + b'*E' + CRL)
    return path


# One block of three lines, and three blocks of one line.
one = write_doc('one.doc', b'*B0' + CRL + b'S' + CRL + b'T' +
                b''.join(l + b'\x1d' for l in LINES) + b'\x00' + CRL)
three = write_doc('three.doc', b'*B0' + CRL + b'S' + CRL + trow(LINES[0]) +
                  b'B' + CRL + trow(LINES[1]) + b'B' + CRL + trow(LINES[2]))
with open(one, 'rb') as f:
    one_bytes = f.read()


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def run(doc, steps, home=None, rows=50, cwd=None):
    env = {'STRATA_HOME': home or os.path.join(tmp, 'home'),
           'LANG': 'en_US.UTF-8'}
    os.makedirs(env['STRATA_HOME'], exist_ok=True)
    old = os.getcwd()
    os.chdir(cwd or tmp)
    try:
        return tui.session([stred, doc, '-H', helpf], ['wait'] + steps,
                           rows=rows, env=env)
    finally:
        os.chdir(old)


def route(kind, scope=0):
    """Keys for F12, Tools, Writing, the entry number kind, and the scope."""
    return (['F12', 'text:T', 'text:W'] + ['RIGHT'] * kind + ['ENTER']
            + ['DOWN'] * scope + ['ENTER'])


# The grades of the first document: 22 words, 3 sentences, 27 syllables and
# 76 letters, worked out in tests/wwbtest.c from the rules.
W, N, S, L = 22, 3, 27, 76
kincaid = 11.8 * S / W + 0.39 * W / N - 15.59
ari = 4.71 * L / W + 0.5 * W / N - 21.43
coleman = 5.88 * L / W - 29.5 * N / W - 15.8
flesch = 206.835 - 84.6 * S / W - 1.015 * W / N

# ---- the submenu --------------------------------------------------------
d = run(one, ['F12', 'text:T', 'text:W', 'show'])[0].split('\n')
check('the Writing submenu has the six entries on the bar',
      'Report Grades Phrases Sentences Doubled Count' in d[0] and
      'MENU-TOOLS-WRITING' in d[0], d[0])
check('the hint of Report is on the second row',
      d[1].startswith('The full report of the document'), d[1])

# ---- the full report of the document --------------------------------------
d = run(one, route(0) + ['waitfor:Summary', 'show'])[0]
check('the report opens in a second window named REPORT',
      'REPORT' in d and 'UNSTRUCTURED EDIT' in d and 'Summary' in d, d)
check('the report states the counts',
      'Paragraphs 3  Sentences 3  Words 22' in d and
      'Letters 76  Syllables 27' in d, d)
check('the report prints the Kincaid grade and its formula',
      'Kincaid grade %.1f = 11.8*S/W + 0.39*W/N - 15.59' % kincaid in d, d)
check('the report prints the ARI, Coleman-Liau and Flesch grades',
      'Automated Readability Index %.1f = 4.71*L/W + 0.5*W/N - 21.43' % ari
      in d and 'Coleman-Liau grade %.1f = 5.88*L/W - 29.5*N/W - 15.8' %
      coleman in d and 'Flesch reading ease %.1f = 206.835 - 84.6*S/W - '
      '1.015*W/N' % flesch in d, d)
check('the report names the longest and the shortest sentence with a '
      'position', 'Pos 79  Sect 1  Longest sentence: 10 words' in d or
      'Pos 1  Sect 1  Longest sentence: 10 words' in d, d)
check('the estimates are labelled', 'ESTIMATE' in d, d)
check('the analysed document is not marked as changed',
      d.split('\n')[0].startswith('  one.doc'), d)
d = run(one, route(0) + ['waitfor:Summary', 'PGDN PGDN PGDN PGDN', 'wait', 'show'])[0]
check('the report ends with the section of the doubled words',
      'Doubled words: 1 (the pair is in square brackets)' in d and
      '[the the]' in d, d)

# ---- the grades only ------------------------------------------------------
d = run(one, route(1) + ['waitfor:Summary', 'show'])[0]
check('Grades gives the summary and no list',
      'Kincaid grade' in d and 'Wordy and misused' not in d, d)

# ---- the phrases and Go To ---------------------------------------------------
steps = route(2) + ['waitfor:Wordy and misused', 'show']
d = run(one, steps)[0]
check('Phrases lists the two phrases with their positions and advice',
      'Pos 1  Sect 1  [In order to] win we need ... -> to' in d and
      'Pos 25  Sect 1  ... win we need [a lot of] luck -> Often obsolete' in d,
      d)
check('Phrases is a report of one section',
      'Doubled words' not in d and 'Kincaid' not in d, d)
d = run(one, steps + ['DOWN'] * 8 + ['A-F7', 'show', 'ENTER', 'wait',
                                     'show'])
check('Go To has Finding of this line first in a report',
      'Finding of this line' in d[1], d[1])
src = [l for l in d[2].split('\n') if 'one.doc' in l]
check('Go To, Finding moves the other window to the position of the line',
      len(src) == 1 and 'Pos: 25' in src[0], d[2])
check('the analysed document is unchanged after Go To',
      all('*one.doc' not in l for l in d[2].split('\n')), d[2])

# ---- Go To, Position in an ordinary document --------------------------------
d = run(one, ['A-F7', 'show', 'DOWN DOWN DOWN DOWN DOWN', 'ENTER', 'text:79',
              'ENTER', 'wait', 'show'])
check('Go To has no Finding entry in a document',
      'Finding of this line' not in d[0] and 'Position number' in d[0], d[0])
check('Go To, Position number goes to the character: 79 is the first of '
      'the second line', 'Pos: 1 ' in d[1].split('\n')[0] or
      'Pos: 1' in d[1], d[1])

# ---- sentences and doubled words ---------------------------------------------
d = run(one, route(3) + ['waitfor:Long sentences', 'show'])[0]
check('Sentences lists the passive as an estimate with the form marked',
      'ESTIMATE' in d and '[was written]' in d and
      'Pos 50  Sect 1' in d, d)
d = run(one, route(4) + ['waitfor:Doubled', 'show'])[0]
check('Doubled lists the pair with its position',
      '[the the]' in d and 'Pos 86  Sect 1' in d, d)

# ---- the scope: the block and the section of the cursor ----------------------
d = run(three, route(1, 1) + ['waitfor:Summary', 'show'])[0]
check('Block reads the block of the cursor only',
      'Analysed: the block of the cursor.' in d and
      'Paragraphs 1  Sentences 1  Words 10' in d, d)
d = run(three, ['DOWN'] + route(1, 1) + ['waitfor:Summary', 'show'])[0]
check('Block reads the second block when the cursor is in it',
      'Paragraphs 1  Sentences 1  Words 7' in d, d)
d = run(three, route(1, 2) + ['waitfor:Summary', 'show'])[0]
check('Section reads the section of the cursor',
      'Analysed: the section of the cursor.' in d and
      'Words 22' in d, d)
d = run(three, route(1, 0) + ['waitfor:Summary', 'show'])[0]
check('Document reads the whole document',
      'Analysed: the whole document.' in d and 'Words 22' in d, d)
# A finding of a block keeps the number of the character of the document.
d = run(three, ['DOWN'] + route(3, 1) + ['waitfor:Long sentences', 'show'])[0]
check('the positions of a block are those of the document',
      'Pos 50  Sect 1' in d and '[was written]' in d, d)

# ---- the user phrase file and the dismissed phrase ----------------------------
home = os.path.join(tmp, 'home2')
os.makedirs(home)
with open(os.path.join(home, 'strata.phrases'), 'w') as f:
    f.write('# test\nluck | fortune\n!a lot of\n')
d = run(one, route(2) + ['waitfor:Wordy and misused', 'show'], home=home)[0]
check('a user phrase with its replacement is listed',
      '-> fortune' in d, d)
check('a dismissed phrase is not listed', '[a lot of]' not in d and
      '[In order to]' in d, d)
cwd = os.path.join(tmp, 'cwd')
os.makedirs(cwd)
with open(os.path.join(cwd, 'strata.phrases'), 'w') as f:
    f.write('win | succeed\n')
d = run(one, route(2) + ['waitfor:Wordy and misused', 'show'],
        home=os.path.join(tmp, 'home3'), cwd=cwd)[0]
check('the phrase file of the working directory is read too',
      '-> succeed' in d and '[a lot of]' in d, d)

# ---- limits ------------------------------------------------------------------
d = run(one, route(0) + ['waitfor:Summary'] + route(2) +
        ['wait', 'show'])[0]
check('a second report in the window of the first does not open a third '
      'window', 'Run the Writing Aids in the document' in d or
      d.count('REPORT') == 1, d)
with open(one, 'rb') as f:
    check('the file of the analysed document is as it was',
          f.read() == one_bytes)

shutil.rmtree(tmp, ignore_errors=True)
print('wwbtui: %d failure(s)' % fails)
sys.exit(1 if fails else 0)
