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

"""Ctrl-C and Ctrl-T on a place that holds no misspelled word (W132): on a
marker, on a space or on a word that is spelled right, Ctrl-C opens no panel
and the message line shows why until the next key; a word that is spelled
wrong opens the panel, and the panel stays open (the screen is read again
after two seconds).  Tools, Spell, Word behaves like Ctrl-C.  Ctrl-T on a
line with no word gives its message on the message line and opens no panel.
The checker is the fake of tests/fakespell.sh.

    STRATA_BUILD_DIR=... python3 -I -B tests/spellmarker.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, re, shutil, sys, tempfile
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
tmp = tempfile.mkdtemp(prefix='spellmarker')
CRL = b'\r\n'
HEAD = (b'*R3' + CRL + b'MR1001' + CRL + b'PP\\1\\\x00' + CRL + b'P1C33' + CRL
        + b'FHA1' + CRL + b'FTT5' + CRL + b'DP0,8500,11000' + CRL)
MARKER = (b'\x136(S' + CRL + b'Tnote text\x1d\x00' + CRL + b'1Pat\x00' + CRL +
          b'22026-11-11 10:00\x00' + CRL + b'\x13)')


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def make(name, text):
    path = os.path.join(tmp, name)
    with open(path, 'wb') as f:
        f.write(HEAD + b'*B0' + CRL + b'S' + CRL + b'T' + text + b'\x1d\x00' +
                CRL + b'*E' + CRL)
    return path


def run(doc, steps):
    env = {'STRATA_HOME': os.path.join(tmp, 'home'), 'LANG': 'en_US.UTF-8',
           'STRATA_SPELL': os.path.join(here, 'fakespell.sh')}
    os.makedirs(env['STRATA_HOME'], exist_ok=True)
    return tui.session([stred, doc, '-H', helpf], ['wait'] + steps, env=env)


BOX = ('Spell Word', 'Press any key', 'Not found in dictionary')
MSG_RIGHT = 'No misspelled word at the cursor'
MSG_NONE = 'No word at the cursor'
WAIT2 = ['wait'] * 4
SPELL_WORD = ['F12', 'text:T', 'text:S', 'text:W']

on_marker = make('marker.doc', MARKER + b' fine')
right = make('right.doc', b'fine')
wrong = make('wrong.doc', b'teh')
space = make('space.doc', b'a  b')

d = run(on_marker, ['HOME', 'C-c', 'show'] + WAIT2 + ['show'])
check('Ctrl-C on a marker opens no panel', not any(b in d[0] for b in BOX),
      d[0])
check('Ctrl-C on a marker says that there is no word', MSG_NONE in d[0], d[0])
check('the message stays for two seconds', MSG_NONE in d[1], d[1])
d = run(on_marker, ['HOME', 'C-c', 'LEFT', 'show'])
check('the next key clears the message', MSG_NONE not in d[0], d[0])
d = run(right, ['HOME', 'C-c', 'show'] + WAIT2 + ['show'])
check('Ctrl-C on a right word opens no panel',
      not any(b in d[0] for b in BOX), d[0])
check('Ctrl-C on a right word says that no word is misspelled',
      MSG_RIGHT in d[0] and MSG_RIGHT in d[1], (d[0], d[1]))
d = run(space, ['HOME', 'RIGHT', 'RIGHT', 'C-c', 'show'])
check('Ctrl-C between two spaces opens no panel',
      not any(b in d[0] for b in BOX) and
      (MSG_NONE in d[0] or MSG_RIGHT in d[0]), d[0])
d = run(wrong, ['HOME', 'C-c', 'show'] + WAIT2 + ['show'])
check('Ctrl-C on a misspelled word opens the panel',
      'Not found in dictionary' in d[0] and 'Spell Word' in d[0], d[0])
check('the panel stays open after two seconds',
      'Not found in dictionary' in d[1] and 'Spell Word' in d[1], d[1])
d = run(wrong, ['HOME', 'C-c', 'ESC', 'show'])
check('Esc closes the panel', 'Not found in dictionary' not in d[0], d[0])
d = run(on_marker, ['HOME'] + SPELL_WORD + ['show'])
check('Tools, Spell, Word on a marker opens no panel and gives the message',
      MSG_NONE in d[0] and not any(b in d[0] for b in BOX), d[0])
d = run(right, ['HOME'] + SPELL_WORD + ['show'])
check('Tools, Spell, Word on a right word opens no panel and gives the '
      'message', MSG_RIGHT in d[0] and not any(b in d[0] for b in BOX), d[0])
d = run(wrong, ['HOME'] + SPELL_WORD + ['show'] + WAIT2 + ['show'])
check('Tools, Spell, Word on a misspelled word opens the panel and it stays',
      'Not found in dictionary' in d[0] and 'Not found in dictionary' in d[1],
      d)
empty = make('empty.doc', b'')
d = run(empty, ['C-t', 'show'] + WAIT2 + ['show'])
# Rocky Linux has no package of the thesaurus: Ctrl-T then says so.
if os.path.isdir('/usr/share/mythes'):
    check('Ctrl-T on an empty line gives the message on the message line',
          'No word selected' in d[0] and 'Press' not in d[0] and
          'No word selected' in d[1], d[0])
else:
    check('Ctrl-T on an empty line says that the thesaurus is not installed',
          'The thesaurus is not installed' in d[0], d[0])
d = run(empty, ['C-c', 'show'])
check('Ctrl-C on an empty line opens no panel',
      not any(b in d[0] for b in BOX), d[0])

shutil.rmtree(tmp, ignore_errors=True)
print('%d failures' % fails)
sys.exit(1 if fails else 0)
