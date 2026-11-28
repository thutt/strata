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

"""The keys for the next and the previous comment (W109,
docs/COMMENT-KEYS.txt): Shift-F8 goes to the next Comment marker and Shift-F7
to the previous one, in the order of the text, whoever made the marker (a
person or the Writing Aids); the search wraps at the end with a message; a
document with no comment gets a message; a comment in a folded section opens
the section; a Keycap marker, a Note and a Table marker are passed; the
entries of Tools, Find do the same; a macro records the keys; the sequences
that the terminals send for the keys are read.

    STRATA_BUILD_DIR=... python3 -I -B tests/commentkeys.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

build = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(build, 'term', 'stred'))
helpf = os.environ.get('STRATA_HELP', os.path.join(build, 'strata.hlp'))
if not os.path.exists(stred):
    print('SKIP: build the programs first')
    sys.exit(0)
fails = 0
tmp = tempfile.mkdtemp(prefix='commentkeys')
CRL = b'\r\n'
HEAD = (b'*R3' + CRL + b'MR1001' + CRL + b'PP\\1\\\x00' + CRL + b'P1C33' + CRL
        + b'FHA1' + CRL + b'FTT5' + CRL + b'DP0,8500,11000' + CRL)


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def comment(who, text):
    return (b'\x136(S' + CRL + b'T' + text + b'\x1d\x00' + CRL + b'1' + who +
            b'\x00' + CRL + b'22026-11-11 10:00\x00' + CRL + b'\x13)')


KEYCAP = b'\x1337(1Enter\x00' + CRL + b'4900' + CRL + b'\x13)'
NOTE = b'\x131(S' + CRL + b'Ta note\x1d\x00' + CRL + b'\x13)'
TABLE = b'\x1329(' + CRL + b'\x13)'


def para(text):
    return b'T' + text + b'\x1d\x00' + CRL


_n = [0]


def write(body):
    _n[0] += 1
    d = os.path.join(tmp, 'd%d' % _n[0])
    os.makedirs(d)
    path = os.path.join(d, 'one.doc')
    with open(path, 'wb') as f:
        f.write(HEAD + body + b'*E' + CRL)
    return path


def flat(*paras):
    return write(b'*B0' + CRL + b'S' + CRL + b''.join(paras))


def run(doc, steps, rows=30, env=None):
    e = {'STRATA_HOME': os.path.join(tmp, 'home'), 'LANG': 'en_US.UTF-8'}
    e.update(env or {})
    os.makedirs(e['STRATA_HOME'], exist_ok=True)
    return tui.session([stred, doc, '-H', helpf], ['wait'] + steps, rows=rows,
                       env=e)


def msg(screen):
    return screen.rstrip('\n').split('\n')[-1].strip()


def msgs(screens):
    return [msg(s) for s in screens]


NEXT = 'S-F8'
PREV = 'S-F7'
SHOW = 'show'
# Tools, Find, then the entry number (Search, Replace, Again, Go To, Next
# Comment, Previous Comment).
MARK = ['F12', 'text:T', 'text:W'] + ['RIGHT'] * 6 + ['ENTER', 'ENTER', 'ENTER']

# A document with three comments of people and, after the Writing Aids ran,
# one finding between the first and the second.  A Keycap, a Note and a Table
# marker are in the text too and are never a stop.
THREE = flat(para(b'Start' + comment(b'Pat', b'one') + KEYCAP),
             para(b'We saw the the tree.' + NOTE),
             para(b'Middle' + TABLE + comment(b'Lee', b'two')),
             para(b'End' + comment(b'Kim', b'three') + b' now.'))

# ---- next, in the order of the text, and the wrap ----
d = run(THREE, [NEXT, SHOW, NEXT, SHOW, NEXT, SHOW, NEXT, SHOW])
m = msgs(d)
check('Shift-F8 goes through three comments and wraps with the message',
      'Comment 1 of 3' in m[0] and 'Comment 2 of 3' in m[1] and
      'Comment 3 of 3' in m[2] and 'Wrapped to the start' in m[3] and
      'Comment 1 of 3' in m[3], m)
d = run(THREE, [PREV, SHOW, PREV, SHOW, PREV, SHOW, PREV, SHOW])
m = msgs(d)
check('Shift-F7 from the start wraps to the end and goes back through them',
      'Wrapped to the end' in m[0] and 'Comment 3 of 3' in m[0] and
      'Comment 2 of 3' in m[1] and 'Comment 1 of 3' in m[2] and
      'Wrapped to the end' in m[3], m)
d = run(THREE, [NEXT, NEXT, PREV, SHOW])
check('next, next, previous is the first comment again',
      'Comment 1 of 3' in msg(d[0]), msg(d[0]))
d = run(THREE, [NEXT, 'text:X', SHOW])
check('the cursor stands on the comment: a typed letter goes after it',
      'Startx' not in d[0] and 'X' in d[0], d[0])

# ---- the markers that are not comments are passed ----
d = run(THREE, [NEXT, NEXT, NEXT, SHOW])
check('a Keycap, a Note and a Table marker are not a stop: three of three',
      'Comment 3 of 3' in msg(d[0]), msg(d[0]))

# ---- no comment ----
NONE = flat(para(b'Nothing here' + KEYCAP + NOTE))
d = run(NONE, [NEXT, SHOW, PREV, SHOW])
check('a document with no comment says so, for both keys',
      msg(d[0]) == 'No comment in the document.' and
      msg(d[1]) == 'No comment in the document.', msgs(d))

# ---- the findings of the Writing Aids are comments too ----
MIXED = flat(para(b'Start' + comment(b'Pat', b'one')),
             para(b'We saw the the tree.'),
             para(b'Middle' + comment(b'Lee', b'two')))
d = run(MIXED, MARK + ['HOME', NEXT, SHOW, NEXT, SHOW, NEXT, SHOW, NEXT, SHOW])
m = msgs(d)
check('the keys visit a finding of the Writing Aids between the comments of '
      'people, in the order of the text',
      'Comment 1 of 3' in m[0] and '(Writing Aids' not in m[0] and
      'Comment 2 of 3 (Writing Aids finding)' in m[1] and
      'Comment 3 of 3' in m[2] and '(Writing Aids' not in m[2] and
      'Wrapped to the start' in m[3], m)
d = run(MIXED, MARK + ['HOME', PREV, SHOW, PREV, SHOW])
m = msgs(d)
check('the previous key visits the finding going back',
      'Comment 3 of 3' in m[0] and
      'Comment 2 of 3 (Writing Aids finding)' in m[1], m)

# ---- a comment in a folded section opens the section ----
FOLDED = write(
    b'*B1' + CRL + b'S' + CRL + b'+' + CRL + b'S' + CRL + para(b'Alpha') +
    para(b'First paragraph here' + comment(b'Pat', b'one') + b' ends.') +
    b'S' + CRL + para(b'Beta') +
    para(b'Second paragraph here' + comment(b'Lee', b'two') + b' ends.') +
    b'-' + CRL)
COLLAPSE = ['DOWN', 'DOWN', 'DOWN', 'A--', 'HOME']
d = run(FOLDED, COLLAPSE + [SHOW, NEXT, SHOW, NEXT, SHOW])
check('the section is folded before the key',
      'Second paragraph' not in d[0], d[0])
check('Shift-F8 to a comment in a folded section opens the section',
      'Second paragraph here[COM "two"]' in d[1] and
      'Comment 2 of 2' in msg(d[1]), d[1])
d = run(FOLDED, COLLAPSE + [PREV, SHOW, PREV, SHOW])
d = d[1:]
check('Shift-F7 to a comment in a folded section opens the section',
      'Wrapped to the end' in msg(d[0]) and 'Comment 2 of 2' in msg(d[0]) and
      'Second paragraph here[COM "two"]' in d[0], d[0])

# ---- the menu: Tools, Find ----
d = run(THREE, ['F12', 'text:T', 'text:F'] + ['RIGHT'] * 4 +
        ['show', 'RIGHT', 'show'])
check('Tools, Find lists Next Comment and Previous Comment with their keys',
      'Next Comment' in d[0] and 'Go to the next comment marker [Shift-F8]'
      in d[0] and 'Go to the previous comment marker [Shift-F7]' in d[1], d)
FINDMENU = ['F12', 'text:T', 'text:F']
d = run(THREE, FINDMENU + ['RIGHT'] * 5 + ['ENTER', SHOW])
check('Tools, Find, Previous Comment goes to the last comment with the '
      'message', 'Wrapped to the end' in msg(d[0]) and
      'Comment 3 of 3' in msg(d[0]), msg(d[0]))
d = run(THREE, FINDMENU + ['RIGHT'] * 4 + ['ENTER', SHOW])
check('Tools, Find, Next Comment goes to the first comment',
      'Comment 1 of 3' in msg(d[0]), msg(d[0]))

# ---- the key strip ----
d = run(THREE, ['show'], rows=25)
strip = d[0].split('\n')[-2:]
check('the key strip at 80 columns keeps its labels whole and F11 and F12 '
      'inside the row (the column of F7 and F8 is wider for the labels of '
      'Shift)',
      'F7: Move' in strip[0] and 'F8: Table' in strip[1] and
      strip[0].rstrip().endswith('F11:') and
      strip[1].rstrip().endswith('F12: Menu') and
      max(len(strip[0]), len(strip[1])) <= 80, d[0])

# ---- a macro that records the key plays back ----
d = run(THREE, ['C-F1', 'wait', 'text:q', 'ENTER', 'text:note', 'INS', 'wait', NEXT,
                'C-F1', 'wait', 'A-q',
                'wait', SHOW, 'A-q', 'wait', SHOW])
m = msgs(d)
check('a macro that records Shift-F8 plays it back: two plays go from the '
      'first comment to the third',
      'Comment 2 of 3' in m[0] and 'Comment 3 of 3' in m[1], m)

# ---- the sequences of the terminals ----
SEQS = [('xterm and tmux, Shift-F8', b'\x1b[19;2~'),
        ('xterm and tmux, Shift-F7', b'\x1b[18;2~'),
        ('the console and rxvt, Shift-F8 as F18', b'\x1b[32~'),
        ('the console and rxvt, Shift-F7 as F17', b'\x1b[31~')]
for name, seq in SEQS:
    nextkey = seq.endswith((b'19;2~', b'32~'))
    d = run(THREE, ['bytes:' + seq.hex(), SHOW])
    want = 'Comment 1 of 3' if nextkey else 'Wrapped to the end'
    check('the sequence of ' + name + ' is read as the key: ' + want,
          want in msg(d[0]), msg(d[0]))

print('commentkeys: %d failures' % fails)
sys.exit(1 if fails else 0)
