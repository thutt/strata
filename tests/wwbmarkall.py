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

"""A run of Mark the findings marks every finding of the part that it reads,
with no limit (W141, docs/WWB-MARKERS.txt): more than 200 findings of one
kind are all marked in one run, a second run gives the same number and no
marker twice, Clear all findings removes every one, a run on a block marks
the findings of that block only, the text is the same with and without the
markers, and a run on the Reference Manual marks every finding that the
report counts.

    STRATA_BUILD_DIR=... python3 -I -B tests/wwbmarkall.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, re, shutil, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

here = os.path.dirname(os.path.abspath(__file__))
build = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(build, 'term', 'stred'))
helpf = os.environ.get('STRATA_HELP', os.path.join(build, 'strata.hlp'))
bindir = os.path.dirname(stred)
wwbtest = os.environ.get('WWBTEST', os.path.join(bindir, 'wwbtest'))
manual = os.environ.get('MANUALDOC', os.path.join(here, '..', 'manual', 'doc',
                                                  'strata-reference-manual.doc'))
if not os.path.exists(stred) or not os.path.exists(wwbtest):
    print('SKIP: build the programs first')
    sys.exit(0)
fails = 0
tmp = tempfile.mkdtemp(prefix='wwbmarkall')
CRL = b'\r\n'
HEAD = (b'*R3' + CRL + b'MR1001' + CRL + b'PP\\1\\\x00' + CRL + b'P1C33' + CRL
        + b'FHA1' + CRL + b'FTT5' + CRL + b'DP0,8500,11000' + CRL)
PASSIVE = b'The report was written by the committee.'
LONG = b' '.join([b'Dogs run and cats sleep soon'] * 8) + b'.'
NPASS = 450
NLONG = 260
WWB = re.compile(rb'\x136\(S\r\nT[^\x13]*?\r\n3wwb-[^\x13]*?\x13\)')
KINDS = re.compile(rb'\r\n3(wwb-[a-z-]+)\x00')
TIMEOUT = 600


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def block(lines):
    return b'T' + b''.join(l + b'\x1d' for l in lines) + b'\x00' + CRL


def make(name, blocks):
    path = os.path.join(tmp, name)
    body = b'*B0' + CRL + b'S' + CRL + (b'B' + CRL).join(
        block(b) for b in blocks)
    with open(path, 'wb') as f:
        f.write(HEAD + body + b'*E' + CRL)
    return path


def run(doc, steps, rows=30):
    env = {'STRATA_HOME': os.path.join(tmp, 'home'), 'LANG': 'en_US.UTF-8'}
    os.makedirs(env['STRATA_HOME'], exist_ok=True)
    return tui.session([stred, doc, '-H', helpf], ['wait'] + steps, rows=rows,
                       env=env)


WRITING = ['F12', 'text:T', 'text:W'] + ['RIGHT'] * 6 + ['ENTER']
MARK = WRITING + ['ENTER', 'ENTER']
MARK_BLOCK = WRITING + ['ENTER', 'DOWN', 'ENTER']
CLEAR_ALL = WRITING + ['DOWN'] * 5 + ['ENTER']
SAVE = ['C-s', 'wait']


# The record 2 of a finding marker is the time of its run, to the minute: two
# runs that are a minute apart give different bytes, so the time is left out.
TIME = re.compile(rb'(\r\n1Writing Aids\x00\r\n2)[^\x00]*\x00')


def saved(doc):
    tui.drop_place(doc)

    data = re.sub(rb'\nMR\d+\r\n', b'\nMR\r\n', open(doc, 'rb').read())

    return TIME.sub(lambda m: m.group(1) + b'TIME\x00', data)


def marks(data):
    return WWB.findall(data)


def kinds(data):
    return [m.group(1).decode() for m in KINDS.finditer(data)]


big = make('big.doc', [[PASSIVE] * NPASS, [LONG] * NLONG])
plain = make('plain.doc', [[PASSIVE] * NPASS, [LONG] * NLONG])
run(plain, SAVE)
plain_bytes = saved(plain)
want = NPASS + NLONG

# ---- more than 200 findings of a kind, all marked in one run ----
d = run(big, MARK + ['waitfor:findings marked', 'show'] + SAVE)
data = saved(big)
raw = open(big, 'rb').read()
check('every finding marker holds the time of its run, which the comparison '
      'of two runs leaves out', len(TIME.findall(raw)) == want,
      (len(TIME.findall(raw)), want))
k = kinds(data)
check('a run marks 450 passive sentences and 260 long sentences, every one',
      len(marks(data)) == want and k.count('wwb-passive-voice') == NPASS and
      k.count('wwb-long-sentence') == NLONG, (len(marks(data)), k[:3]))
check('the message line gives the number marked and none are left over',
      '%d findings marked in the text' % want in d[0] and
      'cannot hold' not in d[0], d[0][-300:])
check('the text is the same with and without the markers',
      WWB.sub(b'', data) == plain_bytes,
      (len(WWB.sub(b'', data)), len(plain_bytes)))

# ---- a second run replaces and never marks a finding twice ----
d = run(big, MARK + ['waitfor:findings marked'] + MARK +
        ['waitfor:findings marked', 'show'] + SAVE)
data2 = saved(big)
check('a second run gives the same number of markers, none twice',
      len(marks(data2)) == want and data2 == data,
      (len(marks(data2)), len(marks(data))))
check('the message of the second run has the same count',
      '%d findings marked in the text' % want in d[0], d[0][-300:])

# ---- Clear all findings removes every one ----
d = run(big, CLEAR_ALL + ['waitfor:findings removed', 'show'] + SAVE)
data3 = saved(big)
check('Clear all findings removes every marker', len(marks(data3)) == 0 and
      data3 == plain_bytes, len(marks(data3)))
check('the message of Clear all has the number removed',
      '%d findings removed' % want in d[0], d[0][-300:])

# ---- a block run marks its own block only ----
d = run(big, MARK_BLOCK + ['waitfor:findings marked', 'show'] + SAVE)
data4 = saved(big)
check('a run on the block of the cursor marks the 450 passive sentences '
      'of that block only', len(marks(data4)) == NPASS and
      set(kinds(data4)) == {'wwb-passive-voice'},
      (len(marks(data4)), set(kinds(data4))))
d = run(big, ['C-END', 'DOWN'] + MARK_BLOCK + ['waitfor:findings marked', 'show'] +
        SAVE)
data5 = saved(big)
check('a run on the second block marks its 260 long sentences only',
      len(marks(data5)) == NLONG and
      set(kinds(data5)) == {'wwb-long-sentence'},
      (len(marks(data5)), set(kinds(data5))))

# ---- the report keeps its lists of 200 lines and counts the rest ----
out = subprocess.run([wwbtest, '--report', big], capture_output=True,
                     text=True, timeout=TIMEOUT).stdout
check('the report lists 200 lines of a kind and counts the rest',
      '%d more are not listed.' % (NPASS - 200) in out and
      '%d more are not listed.' % (NLONG - 200) in out and
      out.count('Pos ') < 500, out.count('Pos '))

# ---- the Reference Manual: every finding that the report counts ----
if os.path.exists(manual):
    ref = os.path.join(tmp, 'ref.doc')
    shutil.copy(manual, ref)
    out = subprocess.run([wwbtest, '--report', ref], capture_output=True,
                         text=True, timeout=TIMEOUT).stdout
    n = [int(x) for x in re.search(
        r'Expletive openers: (\d+)  Doubled words: (\d+)  Phrases: (\d+)',
        out).groups()]
    n.append(int(re.search(r'Passive sentences \(ESTIMATE\): (\d+)',
                           out).group(1)))
    n.append(int(re.search(r'Long sentences \(more than 40 words\): (\d+)',
                           out).group(1)))
    total = sum(n)
    size0 = os.path.getsize(ref)
    t0 = time.time()
    d = run(ref, MARK + ['waitfor:findings marked', 'show'] + SAVE, rows=30)
    spent = time.time() - t0
    got = saved(ref)
    size1 = len(got)
    m = re.search(r'(\d+) findings? marked in the text', d[0])
    cannot = re.search(r'(\d+) in places that cannot hold', d[0])
    print('INFO the Reference Manual: report counts %d, marked %s, in places '
          'that cannot hold a marker %s; the run, the screen and the save '
          'took %.1f s; the file grew from %d to %d bytes'
          % (total, m.group(1) if m else None,
             cannot.group(1) if cannot else 0, spent, size0, size1))
    check('a run on the Reference Manual marks every finding that the '
          'report counts', m is not None and total > 200 and cannot is None
          and int(m.group(1)) == total and len(marks(got)) == total,
          (total, d[0][-300:]))
else:
    print('SKIP: the Reference Manual document is not there')

shutil.rmtree(tmp, ignore_errors=True)
print('wwbmarkall: %d failures' % fails)
sys.exit(1 if fails else 0)
