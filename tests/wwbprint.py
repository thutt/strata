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

"""The report of the Writing Aids is a document like any other: it is saved
with a name in the Editor, and the Printer prints it to a PDF (strprint, never
a printer queue) whose text holds the Summary, the formulas and the findings.

    STRATA_BUILD_DIR=... python3 -I -B tests/wwbprint.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

build = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(build, 'term', 'stred'))
strprint = os.environ.get('STRPRINT', os.path.join(build, 'term', 'strprint'))
helpf = os.environ.get('STRATA_HELP', os.path.join(build, 'strata.hlp'))
for tool in ('pdflatex', 'pdftotext'):
    if shutil.which(tool) is None:
        print('SKIP: %s is not installed' % tool)
        sys.exit(0)
if not os.path.exists(stred) or not os.path.exists(strprint):
    print('SKIP: build the programs first')
    sys.exit(0)
fails = 0
tmp = tempfile.mkdtemp(prefix='wwbprint')
CRL = b'\r\n'
head = (b'*R3' + CRL + b'MR1001' + CRL + b'PP\\1\\\x00' + CRL + b'P1C33' + CRL
        + b'FHA1' + CRL + b'FTT5' + CRL + b'DP0,8500,11000' + CRL)
lines = [b'In order to win we need a lot of luck.',
         b'The report was written by the committee.',
         b'We saw the the tree.']
src = os.path.join(tmp, 'one.doc')
with open(src, 'wb') as f:
    f.write(head + b'*B0' + CRL + b'S' + CRL + b'T' +
            b''.join(l + b'\x1d' for l in lines) + b'\x00' + CRL + b'*E' + CRL)


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


env = {'STRATA_HOME': os.path.join(tmp, 'home'), 'LANG': 'en_US.UTF-8'}
os.makedirs(env['STRATA_HOME'])
os.chdir(tmp)
d = tui.session([stred, src, '-H', helpf],
                ['wait', 'F12', 'text:T', 'text:W', 'ENTER', 'ENTER',
                 'waitfor:Summary', 'C-s', 'waitfor:Save File', 'DOWN',
                 'text:rep', 'INS', 'wait', 'wait', 'show'],
                rows=50, env=env)
rep = os.path.join(tmp, 'rep.doc')
check('the report is saved with a name', os.path.exists(rep), d[0])
pdf = os.path.join(tmp, 'rep.pdf')
r = subprocess.run([strprint, rep, '-o', pdf, '--no-banner'],
                   capture_output=True, text=True, cwd=tmp, timeout=600)
check('the Printer makes a PDF of the report', r.returncode == 0 and
      os.path.exists(pdf), r.stderr)
text = subprocess.run(['pdftotext', '-layout', pdf, '-'],
                      capture_output=True, text=True, timeout=600).stdout
flat = ' '.join(text.split())
check('the printed report has the Summary and the counts',
      'Summary' in flat and 'Paragraphs 3 Sentences 3 Words 22' in flat, flat)
check('the printed report has the formulas',
      '11.8*S/W + 0.39*W/N - 15.59' in flat and
      '206.835 - 84.6*S/W - 1.015*W/N' in flat, flat)
check('the printed report has the findings and the other sections',
      'Pos 1 Sect 1' in flat and '[the the]' in flat and
      'Doubled words' in flat, flat)
with open(src, 'rb') as f:
    check('the document that was read is as it was', b'We saw the the tree.'
          in f.read())
shutil.rmtree(tmp, ignore_errors=True)
print('wwbprint: %d failure(s)' % fails)
sys.exit(1 if fails else 0)
