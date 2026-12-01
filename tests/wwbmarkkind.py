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

"""Tools, Writing, Marks, Clear findings of a kind (W146): the list shows the
kinds of finding that the text holds with their numbers, the choice removes
the markers of that kind and no other, the message gives the number and the
kind, the list of the next call has the kinds that are left, Esc removes
nothing, a text without findings says so, the comment of a person stays, and
the text is the same with and without the markers.

    STRATA_BUILD_DIR=... python3 -I -B tests/wwbmarkkind.py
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
tmp = tempfile.mkdtemp(prefix='wwbmarkkind')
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


def make(lines, person):
    _n[0] += 1
    d = os.path.join(tmp, 'd%d' % _n[0])
    os.makedirs(d)
    path = os.path.join(d, 'one.doc')
    first = lines[0] + (PERSON if person else b'')
    body = first + b'\x1d' + b''.join(l + b'\x1d' for l in lines[1:])
    with open(path, 'wb') as f:
        f.write(HEAD + b'*B0' + CRL + b'S' + CRL + b'T' + body + b'\x00' + CRL
                + b'*E' + CRL)
    return path


def run(doc, steps, rows=30):
    env = {'STRATA_HOME': os.path.join(tmp, 'home'), 'LANG': 'en_US.UTF-8'}
    os.makedirs(env['STRATA_HOME'], exist_ok=True)
    return tui.session([stred, doc, '-H', helpf], ['wait'] + steps, rows=rows,
                       env=env)


WRITING = ['F12', 'text:T', 'text:W'] + ['RIGHT'] * 6 + ['ENTER']
MARK = WRITING + ['ENTER', 'ENTER', 'waitfor:findings marked']
CLEAR_KIND = WRITING + ['DOWN'] * 4 + ['ENTER']
SAVE = ['C-s', 'wait']


def saved(doc):
    tui.drop_place(doc)

    return re.sub(rb'\nMR\d+\r\n', b'\nMR\r\n', open(doc, 'rb').read())


def counts(data):
    return collections.Counter(m.group(1).decode()
                               for m in KINDS.finditer(data))


def fresh(person=True):
    """A document with findings of every kind that is made, marked and saved,
    with its file bytes, the bytes of the same file with no marker and the
    number of markers of each kind."""
    plain = make(LINES, person)
    run(plain, SAVE)
    plain_bytes = saved(plain)
    doc = make(LINES, person)
    run(doc, MARK + SAVE)
    data = saved(doc)

    return doc, data, plain_bytes, counts(data)


doc, data, plain_bytes, have = fresh()
present = [(k, lab) for k, lab in ORDER if have[k] > 0]
total = sum(have.values())
check('the marked document holds at least three kinds of finding',
      len(present) >= 3, have)
check('the text is the same with and without the markers',
      WWB.sub(b'', data) == plain_bytes)

# ---- the list shows each kind with its number ----
d = run(doc, CLEAR_KIND + ['show', 'ESC'])
check('the list is the box Clear Findings of a Kind',
      'Clear Findings of a Kind' in d[0], d[0])
for k, lab in present:
    check('the list shows "%s  %d"' % (lab, have[k]),
          '%s  %d' % (lab, have[k]) in d[0], d[0])
for k, lab in ORDER:
    if have[k] == 0:
        check('the list has no entry for %s, none is marked' % lab,
              lab not in d[0].split('Clear Findings of a Kind', 1)[1], d[0])

# ---- Esc leaves every marker ----
run(doc, CLEAR_KIND + ['ESC'] + SAVE)
data1 = saved(doc)
check('Esc in the list removes nothing', data1 == data)

# ---- each kind: only its markers go ----
for i, (k, lab) in enumerate(present):
    doc2, data2, _, have2 = fresh()
    d = run(doc2, CLEAR_KIND + ['DOWN'] * i + ['ENTER', 'show'] + SAVE)
    after = saved(doc2)
    got = counts(after)
    want = collections.Counter({q: n for q, n in have2.items() if q != k})
    n = have2[k]
    msg = '%d finding%s removed: %s' % (n, '' if n == 1 else 's', lab)
    check('%s: the %d marker(s) of the kind are gone, the others are not '
          'touched' % (lab, n), got == want and
          len(WWB.findall(after)) == total - n, (got, want))
    check('%s: the message is "%s"' % (lab, msg), msg in d[0], d[0])
    check('%s: the text is the same and the comment of a person stays' % lab,
          WWB.sub(b'', after) == plain_bytes and
          after.count(b'1Pat\x00') == 1)

# ---- the list of the next call has the kinds that are left ----
doc3, data3, _, have3 = fresh()
k0, lab0 = present[0]
d = run(doc3, CLEAR_KIND + ['ENTER'] + CLEAR_KIND + ['show', 'ESC'])
check('after one kind is cleared the list no longer has it',
      '%s  %d' % (lab0, have3[k0]) not in d[0] and
      lab0 not in d[0].split('Clear Findings of a Kind', 1)[-1], d[0])

# ---- one kind at a time until none is left ----
steps = []
for _ in present:
    steps += CLEAR_KIND + ['ENTER']
d = run(doc3, steps + ['show'] + SAVE)
after = saved(doc3)
check('clearing the first kind as often as there are kinds leaves no marker',
      len(WWB.findall(after)) == 0 and after == plain_bytes, d[0])
d = run(doc3, CLEAR_KIND + ['show'])
check('a text with no finding says so',
      'No Writing Aids findings in the text' in d[0], d[0])

shutil.rmtree(tmp, ignore_errors=True)
print('wwbmarkkind: %d failures' % fails)
sys.exit(1 if fails else 0)
