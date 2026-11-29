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


"""Ctrl-C on a marker in the X11 Editor (W132): the release of the Ctrl key
does not close a message or a panel.  Before the change, Ctrl-C on a marker
opened a box with the text "There is no word at the cursor" and the release of
Ctrl (reported by the window as a redraw event) closed it at once.  Now a
marker or a right word opens no box and the message line shows why until the
next key; a misspelled word opens the box and it stays, also after the release
of Ctrl and after two seconds.  The Editor runs under Xvfb, the keys come
from xdotool and the screen is the text that the program writes to
$STRATA_X11_DUMP.  The checker is the fake of tests/fakespell.sh.

    STRATA_BUILD_DIR=... python3 -I -B tests/xspellmarker.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, re, sys, time, shutil, struct, subprocess, tempfile
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bindir = os.environ.get('XBIN', os.path.join(os.environ.get('STRATA_BUILD_DIR',
    ''), 'x11'))
sample = os.environ.get('DOCSRC', os.path.join(root, 'tests', 'samples'))
helpf = os.environ.get('STRATA_HELP', os.path.join(
    os.environ.get('STRATA_BUILD_DIR', ''), 'strata.hlp'))
for tool in ('Xvfb', 'xdotool', 'xkbcomp'):
    if not shutil.which(tool): print('SKIP: %s not '
        'installed' % tool); sys.exit(0)
if not os.path.exists(os.path.join(bindir, 'stred')): print('SKIP: run `make '
    'x11` first'); sys.exit(0)

# Xvfb picks a display number that is free (-displayfd).  A number taken
# from the process id could belong to an Xvfb that is still running, and
# then Xvfb fails to start and the tests meet the windows of that server.
dfd_r, dfd_w = os.pipe()
# The server is not reset when the last client leaves (-noreset): a reset
# would bring back the key map that one_level_function_keys changes.
xvfb = subprocess.Popen(['Xvfb', '-noreset', '-displayfd', str(dfd_w),
    '-screen', '0', '1280x800x24'], stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL, pass_fds=(dfd_w,))
os.close(dfd_w)
num = b''
while not num.endswith(b'\n'):
    chunk = os.read(dfd_r, 16)
    if not chunk:
        print('FAIL: Xvfb did not start'); sys.exit(1)
    num += chunk
os.close(dfd_r)
disp = ':' + num.decode().strip()

# The key map of Xvfb gives each of the keys F1 to F12 the symbols
# [F1, F1, F1, F1, XF86Switch_VT_1] on the type CTRL+ALT.  To type F1, xdotool
# 3.20160805 finds that F1 is on a level that needs Alt, and so it presses
# Alt_L around the key: the program is then sent Alt-F1, Alt-F12 and
# Ctrl-Alt-F12 (Ctrl-Alt-F12 is even the keysym XF86Switch_VT_12) although
# the test asked for F1, F12 and Ctrl-F12.  The program is right to take the
# Alt state of the events it gets.  Give the function keys one level, as the
# keyboard of a person who has no virtual consoles to switch has.
def one_level_function_keys(display):
    km = subprocess.run(['xkbcomp', '-xkb', display, '-'],
        capture_output=True, text=True, timeout=600).stdout
    km = re.sub(r'(key <FK\d\d> \{\s*)type= "CTRL\+ALT",\s*'
        r'symbols\[Group1\]= \[\s*(F\d+),[^\]]*\]',
        r'\1type= "ONE_LEVEL", symbols[Group1]= [ \2 ]', km)
    subprocess.run(['xkbcomp', '-w0', '-', display], input=km, text=True,
        capture_output=True, timeout=600)
one_level_function_keys(disp)
tmp = tempfile.mkdtemp(); dump = os.path.join(tmp, 'dump')
# No test may start a real program that opens a PDF: xdg-open, gio and open
# are guards (tests/shadowbin) at the front of PATH.
shadowbin = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         'shadowbin')
env = dict(os.environ, DISPLAY=disp, STRATA_X11_DUMP=dump,
    PATH=shadowbin + ':' + os.environ.get('PATH', ''),
    XDG_CONFIG_HOME=os.path.join(tmp, 'cfg'),
    STRATA_HOME=os.path.join(tmp, 'strata-home'), SHELL='/bin/true',
    STRATA_SPELL=os.path.join(os.path.dirname(os.path.abspath(__file__)),
    'fakespell.sh'))
fails = 0; procs = []

def xdo(*a):
    return subprocess.run(['xdotool'] + list(a), env=env, capture_output=True,
        text=True, timeout=600).stdout.strip()
def start(args, cwd=None):
    if os.path.exists(dump): os.remove(dump)
    p = subprocess.Popen(args, env=env, cwd=cwd, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL); procs.append(p)
    wait(lambda s: len(s) > 0); return p
def flat(s):
    # The text of a screen on one line: the frames of boxes are dropped and
    # a message that a box wraps (a long path) is joined again.
    return ' '.join(re.sub('[\u2551\u2554\u2557\u255a\u255d\u2550]', ' ',
        s).split())
def screen():
    try: return open(dump, encoding='utf-8').read()
    except OSError: return ''
def wait(pred, t=6.0):
    end = time.time() + t; s = ''
    while time.time() < end:
        s = screen()
        if s and pred(s): return s
        time.sleep(0.1)
    return s
def win(name):
    for _ in range(40):
        w = xdo('search', '--name', '^%s$' % name)
        if w: return w.split()[0]
        time.sleep(0.1)
    return None
def key(w, *keys): subprocess.run(['xdotool', 'key', '--window', w, '--delay',
    '70'] + list(keys), env=env, capture_output=True, timeout=600)
def typ(w, s): subprocess.run(['xdotool', 'type', '--window', w, '--delay',
    '40', s], env=env, capture_output=True, timeout=600)
def pixel(w, x, y):
    """The color 0xRRGGBB of the pixel (x, y) of the window, as the X
    server shows it (xwd writes the window, with a header of 25 numbers)."""
    data = subprocess.run(['xwd', '-id', w, '-silent'], env=env,
        capture_output=True, timeout=600).stdout
    h = struct.unpack('>25I', data[:100])
    base = h[0] + h[19] * 12
    if y < 0:
        y += h[5]
    bpp = h[11] // 8
    raw = data[base + y * h[12] + x * bpp:base + y * h[12] + (x + 1) * bpp]
    v = int.from_bytes(raw, 'little' if h[7] == 0 else 'big')
    rgb = 0
    for mask in (h[14], h[15], h[16]):
        shift = (mask & -mask).bit_length() - 1
        rgb = (rgb << 8) | (((v & mask) >> shift) * 255 // (mask >> shift))
    return rgb
def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra))); fails += 0 if cond else 1




CRL = b'\r\n'
HEAD = (b'*R3' + CRL + b'MR1001' + CRL + b'PP\\1\\\x00' + CRL + b'P1C33' +
        CRL + b'FHA1' + CRL + b'FTT5' + CRL + b'DP0,8500,11000' + CRL)
MARKER = (b'\x136(S' + CRL + b'Tnote text\x1d\x00' + CRL + b'1Pat\x00' + CRL +
          b'22026-11-11 10:00\x00' + CRL + b'\x13)')


def write(name, text):
    path = os.path.join(tmp, name)
    open(path, 'wb').write(HEAD + b'*B0' + CRL + b'S' + CRL + b'T' + text +
                           b'\x1d\x00' + CRL + b'*E' + CRL)
    return path


def box_open(s):
    return 'Spell Word' in s or 'Press any key' in s


def ctrl_c(w, delay=400):
    """Ctrl-C, with a pause of delay milliseconds between the four events (Ctrl
    down, C down, C up, Ctrl up), so that the Ctrl key is let go later than
    the key C."""
    subprocess.run(['xdotool', 'key', '--window', w, '--delay', str(delay),
                    'ctrl+c'], env=env, capture_output=True, timeout=60)


def open_doc(path):
    start([os.path.join(bindir, 'stred'), '-H', helpf, path])
    w = win('stred')
    key(w, 'ctrl+Home')
    return w


MARK = write('marker.doc', MARKER + b' fine')
RIGHT = write('right.doc', b'fine')
WRONG = write('wrong.doc', b'teh')
try:
    p = start([os.path.join(bindir, 'stred'), '-H', helpf, MARK])
    w = win('stred')
    key(w, 'Home')
    ctrl_c(w)
    s = wait(lambda s: 'No word at the cursor' in s)
    check('x11: Ctrl-C on a marker gives the message', 'No word at the cursor'
          in s, s)
    check('x11: Ctrl-C on a marker opens no box', not box_open(s), s)
    time.sleep(2.0)
    s = screen()
    check('x11: the message is still there after the release of Ctrl and two '
          'seconds', 'No word at the cursor' in s and not box_open(s), s)
    xdo('keydown', '--window', w, 'Control_L')
    xdo('keyup', '--window', w, 'Control_L')
    time.sleep(0.5)
    s = screen()
    check('x11: Ctrl pressed and released alone changes no message',
          'No word at the cursor' in s, s)
    p.terminate(); p.wait(timeout=20)

    p = start([os.path.join(bindir, 'stred'), '-H', helpf, RIGHT])
    w = win('stred')
    key(w, 'Home')
    ctrl_c(w)
    s = wait(lambda s: 'No misspelled word at the cursor' in s)
    check('x11: Ctrl-C on a right word gives the message and no box',
          'No misspelled word at the cursor' in s and not box_open(s), s)
    p.terminate(); p.wait(timeout=20)

    p = start([os.path.join(bindir, 'stred'), '-H', helpf, WRONG])
    w = win('stred')
    key(w, 'Home')
    ctrl_c(w)
    s = wait(lambda s: 'Not found in dictionary' in s)
    check('x11: Ctrl-C on a misspelled word opens the box',
          'Not found in dictionary' in s, s)
    time.sleep(2.0)
    s = screen()
    check('x11: the box stays open after the release of Ctrl and two seconds',
          'Not found in dictionary' in s, s)
    key(w, 'Escape')
    s = wait(lambda s: 'Not found in dictionary' not in s)
    check('x11: Esc closes the box', 'Not found in dictionary' not in s, s)
    p.terminate(); p.wait(timeout=20)

    # A box that waits for any key (no checker on the machine) is not closed
    # by the release of Ctrl either.
    env['STRATA_SPELL'] = '/nonexistent/no-spell-checker'
    p = start([os.path.join(bindir, 'stred'), '-H', helpf, WRONG])
    w = win('stred')
    key(w, 'Home')
    ctrl_c(w)
    s = wait(lambda s: 'Press any key' in s)
    check('x11: a box with no checker opens', 'Press any key' in s, s)
    time.sleep(2.0)
    s = screen()
    check('x11: that box stays open after the release of Ctrl and two '
          'seconds', 'Press any key' in s, s)
    key(w, 'Escape')
    s = wait(lambda s: 'Press any key' not in s)
    check('x11: a key closes that box', 'Press any key' not in s, s)
    p.terminate(); p.wait(timeout=20)
finally:
    for q in procs:
        if q.poll() is None:
            q.terminate()
    xvfb.terminate()
    try:
        xvfb.wait(timeout=20)
    except subprocess.TimeoutExpired:
        xvfb.kill()
    shutil.rmtree(tmp, ignore_errors=True)
print('%d failures' % fails)
sys.exit(1 if fails else 0)
