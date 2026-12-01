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

"""The cursor of a text field in a panel is drawn in the X11 version (W130).
The cursor of the document may be on a picture (here a keycap that a LaTeX
run made, the Keycap Format has a Scale of its own); the picture has a frame
in the color of the cursor, and the frame must not take the place of the
cursor of the panel.  The test opens F12, Print, Preview, Document under
Xvfb, moves to the text fields and counts the pixels of the cursor color in
the lower part of the window, where the panel is: the cursor of the field is
a block of one cell.  The settings file is the one of the owner (a color of
the normal text, a character set).  The Xft branch and the branch of the
server fonts are run; a toggle has no cursor, which is the control.

    XBIN=... python3 -I -B tests/xpanelcursor.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, shutil, struct, subprocess, sys, tempfile, time
bindir = os.environ.get('XBIN', os.path.join(os.environ.get('STRATA_BUILD_DIR',
    ''), 'x11'))
helpf = os.environ.get('STRATA_HELP', os.path.join(os.path.dirname(bindir),
    'strata.hlp'))
for tool in ('Xvfb', 'xdotool', 'xwd', 'pdflatex', 'pdftoppm'):
    if not shutil.which(tool):
        print('SKIP: %s not installed' % tool)
        sys.exit(0)
if not os.path.exists(os.path.join(bindir, 'stred')):
    print('SKIP: run `make x11` first')
    sys.exit(0)

LIMIT = 120
CURSOR = (0xFF, 0xB0, 0x00)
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
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xkeymap
import xrest
xkeymap.one_level_function_keys(disp)
tmp = tempfile.mkdtemp()
fails = 0
CRLF = b'\r\n'
EOL = b'\x1d'
KEYCAP = b'\x1337(1Ctrl-S\x00' + CRLF + b'\x13)'
DOC = (b'*R3' + CRLF + b'MR1001' + CRLF + b'PP\\1\\\x00' + CRLF +
       b'P1C33' + CRLF + b'FHA1' + CRLF + b'FTT5' + CRLF +
       b'DP0,8500,11000' + CRLF + b'OKS1500' + CRLF + b'*B0' + CRLF +
       b'S' + CRLF + b'T' + KEYCAP + b' to continue.' + EOL + b'\x00' +
       CRLF + b'*E' + CRLF)
CONFIG = 'terminal_charset=ascii\nterminal_color_normal_fg=yellow\n'


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def xdo(env, *a):
    return subprocess.run(['xdotool'] + list(a), env=env,
        capture_output=True, text=True, timeout=LIMIT)


def cursor_pixels(env, w):
    """The pixels of the cursor color below the first rows of the window."""
    data = subprocess.run(['xwd', '-silent', '-id', w], env=env,
        capture_output=True, timeout=LIMIT).stdout
    h = struct.unpack('>25I', data[:100])
    off = h[0] + h[19] * 12
    width, height, bpl = h[4], h[5], h[12]
    n = 0
    for y in range(120, height - 80):
        row = data[off + y * bpl: off + y * bpl + width * 4]
        for x in range(width):
            if (row[x * 4 + 2], row[x * 4 + 1], row[x * 4]) == CURSOR:
                n += 1
    return n


def run(xft):
    home = os.path.join(tmp, 'home')
    shutil.rmtree(home, ignore_errors=True)
    os.makedirs(home)
    fd = os.open(os.path.join(home, 'config'), os.O_WRONLY | os.O_CREAT,
        0o600)
    os.write(fd, CONFIG.encode())
    os.close(fd)
    doc = os.path.join(tmp, 'p.doc')
    open(doc, 'wb').write(DOC)
    env = dict(os.environ, DISPLAY=disp, STRATA_X11_SIZE='16',
        STRATA_HOME=home, XDG_CACHE_HOME=os.path.join(tmp, 'cache'),
        SHELL='/bin/true')
    if not xft:
        env['STRATA_X11_XFT'] = '0'
    p = subprocess.Popen([os.path.join(bindir, 'stred'), '-H', helpf, doc],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        w = None
        for _ in range(100):
            out = xdo(env, 'search', '--name', '^stred$').stdout.split()
            if out:
                w = out[0]
                break
            time.sleep(0.1)
        xrest.at_rest(p.pid)
        xdo(env, 'windowfocus', w)
        xrest.at_rest(p.pid)
        for k in ('F12', 'p', 'p', 'd'):
            xdo(env, 'key', k)
            xrest.at_rest(p.pid)
        xrest.at_rest(p.pid)
        toggle = cursor_pixels(env, w)
        xdo(env, 'key', 'Down')
        xrest.at_rest(p.pid)
        empty = cursor_pixels(env, w)
        xdo(env, 'type', 'ABC')
        xrest.at_rest(p.pid)
        typed = cursor_pixels(env, w)
        xdo(env, 'key', 'Down', 'Down', 'Down')
        xrest.at_rest(p.pid)
        mark = cursor_pixels(env, w)
        return toggle, empty, typed, mark
    finally:
        p.terminate()
        p.wait(timeout=LIMIT)


try:
    for xft in (True, False):
        label = 'Xft' if xft else 'server fonts'
        toggle, empty, typed, mark = run(xft)
        check('%s: a toggle has no cursor (the control)' % label,
              toggle == 0, toggle)
        check('%s: the empty field Preview from Section has the cursor, '
              'with the cursor of the document on a picture' % label,
              empty >= 60, empty)
        check('%s: the cursor follows the typed text' % label, typed >= 60,
              typed)
        check('%s: the field Watermark Text has the cursor' % label,
              mark >= 60, mark)
finally:
    xvfb.terminate()
    shutil.rmtree(tmp, ignore_errors=True)

print('xpanelcursor: %d failures' % fails)
sys.exit(1 if fails else 0)
