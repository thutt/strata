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

"""The section of the title page (W147).  The title page is the blocks of the
root section and every chapter is a subsection of the root, so the section of
the title page was the whole document.  With the cursor in the title page,
Edit, Section (Ctrl-^) shows the title page alone, and the Writing Aids with
the choice Section read the title page alone; with the cursor in a chapter the
section is that chapter.  The checks of Preview Section and Print Current
Section Only? are in tests/edtest.c (title_page_tests), which makes the part
that both of them print.

    STRATA_BUILD_DIR=... python3 -I -B tests/titlesect.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

build = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(build, 'term', 'stred'))
helpf = os.environ.get('STRATA_HELP', os.path.join(build, 'strata.hlp'))
if not os.path.exists(stred):
    print('SKIP: build the programs first')
    sys.exit(0)
fails = 0
tmp = tempfile.mkdtemp(prefix='titlesect')
CRL = b'\r\n'
HEAD = (b'*R3' + CRL + b'MR1001' + CRL + b'PP\\1\\\x00' + CRL + b'P1C33' + CRL
        + b'FHA1' + CRL + b'FTT5' + CRL + b'DP0,8500,11000' + CRL)


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def block(text):
    return b'B' + CRL + b'T' + text + b'\x1d\x00' + CRL


def make():
    """A structured document: a title page (the blocks of the root section)
    that has no finding, and two chapters; the first chapter has a doubled
    word."""
    path = os.path.join(tmp, 'doc.doc')
    body = (b'*B1' + CRL + b'S' + CRL + block(b'The title page of the book') +
            block(b'Written for the test') + b'+' + CRL +
            b'S' + CRL + block(b'First chapter') +
            block(b'We saw the the tree in the garden.') +
            b'S' + CRL + block(b'Second chapter') +
            block(b'Nothing is wrong here.') + b'-' + CRL + b'*E' + CRL)
    with open(path, 'wb') as f:
        f.write(HEAD + body)
    return path


def run(doc, steps, rows=30):
    env = {'STRATA_HOME': os.path.join(tmp, 'home'), 'LANG': 'en_US.UTF-8'}
    os.makedirs(env['STRATA_HOME'], exist_ok=True)
    return tui.session([stred, doc, '-H', helpf], ['wait'] + steps, rows=rows,
                       env=env)


# Tools, Writing, Marks, Mark the findings, then the part: Section.
WRITING = ['F12', 'text:T', 'text:W'] + ['RIGHT'] * 6 + ['ENTER']
MARK_SECTION = WRITING + ['ENTER', 'DOWN', 'DOWN', 'ENTER', 'wait']
CTRL_CARET = ['bytes:1e', 'wait']


def screens(steps):
    return run(make(), steps)


# The cursor starts in the first block of the document: the title page.
s = screens(['show'] + CTRL_CARET + ['show'] + CTRL_CARET + ['show'])
check('the cursor starts in the title page', 'The title page of the book' in
      s[0], s[0])
check('Edit, Section on the title page shows the title page alone',
      'The title page of the book' in s[1] and 'First chapter' not in s[1] and
      'Second chapter' not in s[1], s[1])
check('Edit, Section on the title page says SECTION EDIT',
      'SECTION EDIT' in s[1], s[1])
check('Ctrl-^ again shows the whole document',
      'First chapter' in s[2], s[2])

# The Writing Aids read the section of the cursor: the title page alone.
s = screens(MARK_SECTION + ['show'])
check('Mark the findings with Section on the title page finds nothing',
      'No findings in the section of the cursor' in s[-1], s[-1])

# The cursor in the first chapter: the section is the chapter.
CHAPTER = ['DOWN'] * 3
s = screens(['show'] + CHAPTER + ['show'] + MARK_SECTION + ['show'])
check('Mark the findings with Section in a chapter marks its finding',
      '1 finding marked in the text' in s[-1], s[-1])

shutil.rmtree(tmp, ignore_errors=True)
print('titlesect: %d failures' % fails)
sys.exit(1 if fails != 0 else 0)
