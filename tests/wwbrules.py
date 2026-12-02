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

"""The rules of the Writing Aids that Setup turns on and off (W145): with no
settings file every rule is on except the doubled words; the keys wa_long,
wa_expletive, wa_passive, wa_doubled and wa_phrases (yes or no) turn a rule
on or off; a wrong value keeps the default; the markers of a rule that is off
are not made, and the markers of such a rule that are in the text already stay
when Mark the findings runs again (Clear findings of a kind removes them); the
Summary says that a rule is off.

    STRATA_BUILD_DIR=... python3 -I -B tests/wwbrules.py
"""
import sys as _s; _s.dont_write_bytecode = True
import collections, os, re, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

build = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(build, 'term', 'stred'))
helpf = os.environ.get('STRATA_HELP', os.path.join(build, 'strata.hlp'))
if not os.path.exists(stred):
    print('SKIP: build the programs first')
    sys.exit(0)
fails = 0
tmp = tempfile.mkdtemp(prefix='wwbrules')
CRL = b'\r\n'
HEAD = (b'*R3' + CRL + b'MR1001' + CRL + b'PP\\1\\\x00' + CRL + b'P1C33' + CRL
        + b'FHA1' + CRL + b'FTT5' + CRL + b'DP0,8500,11000' + CRL)
LONG = b' '.join([b'Dogs run and cats sleep soon'] * 8) + b'.'
LINES = [b'In order to win we need a lot of luck.',
         b'The report was written by the committee.',
         b'The ship was sunk by the storm.',
         LONG,
         b'We saw the the tree.']
# A comment of a person: the nested text, the name and the time.
PERSON = (b'\x136(S' + CRL + b'TCheck this date.\x1d\x00' + CRL +
          b'1Pat\x00' + CRL + b'22026-11-11 10:00\x00' + CRL + b'\x13)')
WWB = re.compile(rb'\x136\(S\r\nT[^\x13]*?\r\n3wwb-[^\x13]*?\x13\)')
KINDS = re.compile(rb'\r\n3(wwb-[a-z-]+)\x00')
# The kinds in the order of the list, with the label of each.
ORDER = [('wwb-long-sentence', 'Long sentence'),
         ('wwb-expletive-opening', 'Expletive opening'),
         ('wwb-passive-voice', 'Passive voice'),
         ('wwb-doubled-word', 'Doubled word'),
         ('wwb-wordy-phrase', 'Wordy phrase')]


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


_n = [0]


def make(lines):
    _n[0] += 1
    d = os.path.join(tmp, 'd%d' % _n[0])
    os.makedirs(d)
    path = os.path.join(d, 'one.doc')
    body = b''.join(l + b'\x1d' for l in lines)
    with open(path, 'wb') as f:
        f.write(HEAD + b'*B0' + CRL + b'S' + CRL + b'T' + body + b'\x00' + CRL
                + b'*E' + CRL)
    return path


def run(doc, steps, settings=None, rows=30):
    """The Editor on a document, with the file of the settings that the text
    names (None: no file at all)."""
    home = os.path.join(tmp, 'home')
    shutil.rmtree(home, ignore_errors=True)
    os.makedirs(home, mode=0o700)
    if settings is not None:
        with open(os.path.join(home, 'config'), 'w') as f:
            f.write(settings)
        os.chmod(os.path.join(home, 'config'), 0o600)
    env = {'STRATA_HOME': home, 'LANG': 'en_US.UTF-8'}
    return tui.session([stred, doc, '-H', helpf], ['wait'] + steps, rows=rows,
                       env=env)


WRITING = ['F12', 'text:T', 'text:W'] + ['RIGHT'] * 6 + ['ENTER']
MARK = WRITING + ['ENTER', 'ENTER', 'waitfor:marked in the text']
SUMMARY = ['F12', 'text:T', 'text:W', 'ENTER', 'ENTER']
SAVE = ['C-s', 'wait']


def saved(doc):
    tui.drop_place(doc)

    return re.sub(rb'\nMR\d+\r\n', b'\nMR\r\n', open(doc, 'rb').read())


def counts(data):
    return collections.Counter(m.group(1).decode()
                               for m in KINDS.finditer(data))


def marked(settings):
    """The markers of each kind that a run makes on a fresh document."""
    doc = make(LINES)
    run(doc, MARK + SAVE, settings)

    return counts(saved(doc))


# A sentence that opens with an expletive, so that every kind has a finding.
LINES = LINES + [b'There is a plan that we all know about.']
ALL = [k for k, _ in ORDER]
ON = '\n'.join('wa_%s=yes' % w for w in
               ('long', 'expletive', 'passive', 'doubled', 'phrases')) + '\n'
KEY = {'wwb-long-sentence': 'wa_long', 'wwb-expletive-opening':
       'wa_expletive', 'wwb-passive-voice': 'wa_passive',
       'wwb-doubled-word': 'wa_doubled', 'wwb-wordy-phrase': 'wa_phrases'}

# ---- no settings file: every rule is on except the doubled words ----
have = marked(None)
for k in ALL:
    if k == 'wwb-doubled-word':
        check('no settings file: the doubled words are off, no marker of '
              'them', have[k] == 0, have)
    else:
        check('no settings file: %s is on, it is marked' % k, have[k] > 0,
              have)

# ---- every rule on in the file: all the kinds are marked ----
on = marked(ON)
check('every key yes: all five kinds are marked', all(on[k] > 0 for k in ALL),
      on)

# ---- each rule off in the file, the others on ----
for k in ALL:
    text = ON.replace('%s=yes' % KEY[k], '%s=no' % KEY[k])
    got = marked(text)
    check('%s=no: no marker of %s, the others as before' % (KEY[k], k),
          got[k] == 0 and all(got[q] == on[q] for q in ALL if q != k),
          (got, on))

# ---- a wrong value keeps the default ----
got = marked('wa_passive=maybe\nwa_doubled=perhaps\n')
check('a wrong value keeps the default: the passives are on, the doubled '
      'words are off', got['wwb-passive-voice'] > 0 and
      got['wwb-doubled-word'] == 0, got)

# ---- the report says that a rule is off ----
d = run(make(LINES), SUMMARY + ['show', 'ESC'], None, rows=70)
check('the Summary says that the doubled words are off',
      'Doubled words: off' in d[0].replace('\n', ' '), d[0])
d = run(make(LINES), SUMMARY + ['show', 'ESC'], ON, rows=70)
check('with every rule on the Summary does not say off',
      'off (Setup, Writing Aids)' not in d[0] and
      'Doubled words: off' not in d[0], d[0])
d = run(make(LINES), SUMMARY + ['show', 'ESC'],
        ON.replace('wa_long=yes', 'wa_long=no'), rows=70)
check('with the long sentences off the Summary says so',
      'Long sentences: off' in d[0].replace('\n', ' '), d[0])

# ---- the markers of a rule that is off stay when Mark runs again ----
doc = make(LINES)
run(doc, MARK + SAVE, ON)
first = counts(saved(doc))
check('the first run (every rule on) marks the doubled words',
      first['wwb-doubled-word'] > 0, first)
run(doc, MARK + SAVE, ON.replace('wa_doubled=yes', 'wa_doubled=no'))
second = counts(saved(doc))
check('a second run with the doubled words off leaves their markers and '
      'marks the others again, none twice',
      second == first, (second, first))
run(doc, MARK + SAVE, ON.replace('wa_passive=yes', 'wa_passive=no'))
third = counts(saved(doc))
check('a third run with the passives off leaves their markers',
      third == first, (third, first))

# ---- Clear findings of a kind removes the markers of a rule that is off ----
CLEAR_KIND = WRITING + ['DOWN'] * 4 + ['ENTER']
present = [k for k in ALL if first[k] > 0]
i = present.index('wwb-doubled-word')
run(doc, CLEAR_KIND + ['DOWN'] * i + ['ENTER'] + SAVE,
    ON.replace('wa_doubled=yes', 'wa_doubled=no'))
after = counts(saved(doc))
check('Clear findings of a kind removes the doubled word markers although '
      'the rule is off', after['wwb-doubled-word'] == 0 and
      all(after[q] == first[q] for q in ALL if q != 'wwb-doubled-word'),
      (after, first))

shutil.rmtree(tmp, ignore_errors=True)
print('wwbrules: %d failures' % fails)
sys.exit(1 if fails else 0)
