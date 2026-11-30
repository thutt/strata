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

"""A keycap is one word of a line.  When it does not fit at the end of a line
it moves to the next line as a whole, with its padding: the first cell of its
box must not stay alone at the end of the first line (W116), and a legend
with a space (Page Down) must not be split.  The test opens documents under
Xvfb whose lines have one keycap at the right margin, one line for each of
several lengths of the text before it, so that the keycap falls before, at
and after the margin, and checks on the text of the screen that the padding
cell is in the row of its legend (a row that begins with the legend has left
its padding at the end of the row before), that the legend is whole, and that
every keycap is on the screen once."""
import sys as _s; _s.dont_write_bytecode = True
import os, shutil, subprocess, sys, tempfile, time
bindir = os.environ.get('XBIN', os.path.join(os.environ.get('STRATA_BUILD_DIR',
    ''), 'x11'))
for tool in ('Xvfb',):
    if not shutil.which(tool):
        print('SKIP: %s not installed' % tool)
        sys.exit(0)
if not os.path.exists(os.path.join(bindir, 'stred')):
    print('SKIP: run `make x11` first')
    sys.exit(0)

dfd_r, dfd_w = os.pipe()
xvfb = subprocess.Popen(['Xvfb', '-noreset', '-displayfd', str(dfd_w),
    '-screen', '0', '1280x1024x24'], stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL, pass_fds=(dfd_w,))
os.close(dfd_w)
num = b''
while not num.endswith(b'\n'):
    chunk = os.read(dfd_r, 16)
    if not chunk:
        print('FAIL: Xvfb did not start')
        sys.exit(1)
    num += chunk
os.close(dfd_r)
disp = ':' + num.decode().strip()
tmp = tempfile.mkdtemp()
dump = os.path.join(tmp, 'dump')
fails = 0
procs = []
CRLF = b'\r\n'
EOL = b'\x1d'
HEADER = (b'*R3' + CRLF + b'MR1001' + CRLF + b'PP\\1\\\x00' + CRLF +
          b'P1C33' + CRLF + b'FHA1' + CRLF + b'FTT5' + CRLF +
          b'DP0,8500,11000' + CRLF)
LENGTHS = range(60, 76)


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def keycap(legend):
    return b'\x1337(1' + legend.encode() + b'\x00' + CRLF + b'\x13)'


def document(legend):
    """One line for each length: the plain letters, a space, the keycap."""
    text = b''
    for n in LENGTHS:
        text += b'a' * n + b' ' + keycap(legend) + b' z' + EOL
    text = text[:-1] + b' end' + EOL
    return (HEADER + b'*B0' + CRLF + b'S' + CRLF + b'T' + text +
            b'\x00' + CRLF + b'*E' + CRLF)


def screen():
    try:
        return open(dump, encoding='utf-8').read()
    except OSError:
        return ''


def run(legend):
    """Start the Editor on the document and return the rows of the screen
    once the last line is on it."""
    if os.path.exists(dump):
        os.remove(dump)
    doc = os.path.join(tmp, 'k.doc')
    open(doc, 'wb').write(document(legend))
    env = dict(os.environ, DISPLAY=disp, STRATA_X11_DUMP=dump,
        STRATA_X11_SIZE='16', STRATA_HOME=os.path.join(tmp, 'home'),
        XDG_CONFIG_HOME=os.path.join(tmp, 'cfg'),
        XDG_CACHE_HOME=os.path.join(tmp, 'cache'), SHELL='/bin/true',
        PATH='/nonexistent')
    p = subprocess.Popen([os.path.join(bindir, 'stred'), doc], env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    procs.append(p)
    end = time.time() + 240
    s = ''
    while time.time() < end:
        s = screen()
        if s and ' end' in s:
            break
        time.sleep(0.3)
    time.sleep(1.0)
    s = screen()
    p.terminate()
    p.wait(timeout=60)
    return s.split('\x01')[0].split('\n')


try:
    for legend in ('Ctrl-S', 'Page Down'):
        rows = run(legend)
        where = [(y, r.find(legend)) for y, r in enumerate(rows)
                 if legend in r]
        check('%s: every keycap is on the screen once (%d)' %
            (legend, len(LENGTHS)), len(where) == len(LENGTHS),
            '\n'.join(rows))
        alone = [(y, x) for y, x in where if x < 1 or rows[y][x - 1] != ' ']
        check('%s: the padding cell is in the row of the legend' % legend,
            not alone, '\n'.join(rows))
        words = legend.split()
        if len(words) > 1:
            split = [y for y, r in enumerate(rows)
                     if words[0] in r and legend not in r and
                     r.rstrip().endswith(words[0])]
            check('%s: the legend is not split' % legend, not split,
                '\n'.join(rows))
finally:
    for p in procs:
        if p.poll() is None:
            p.terminate()
    xvfb.terminate()
    shutil.rmtree(tmp, ignore_errors=True)

print('xkeywrap: %d failures' % fails)
sys.exit(1 if fails else 0)
