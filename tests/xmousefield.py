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
"""The mouse in the panels with fields (X11 window).  A click in an edit field
puts that field in the focus and the cursor at the character that was clicked
(a click right of the text is the end of it); a click on the label gives the
focus; a click on a field of choices gives it the focus, and a second click on
its value gives the next entry, as the space bar does; a click outside the
panel does nothing.  The panels of the Editor (Preview Document, Search, the
prompt of Go To Position) and the Setup panel of the Document Manager are
tried under Xvfb with xdotool.

    XBIN=... STRATA_HELP=... python3 -I tests/xmousefield.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, re, sys, time, shutil, struct, subprocess, tempfile
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bindir = os.environ.get('XBIN', os.path.join(os.environ.get('STRATA_BUILD_DIR',
    ''), 'x11'))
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
    STRATA_HOME=os.path.join(tmp, 'strata-home'), SHELL='/bin/true')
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


fails = 0
cw = chh = 0
CRLF = b'\r\n'
EOL = b'\x1d'
HEADER = (b'*R3' + CRLF + b'MR1001' + CRLF + b'PP\\1\\\x00' + CRLF +
          b'P1C33' + CRLF + b'FHA1' + CRLF + b'FTT5' + CRLF +
          b'DP0,8500,11000' + CRLF)


def rows_of(s):
    # The screen rows (without the lines that begin with the mark \x01).
    return [l for l in s.split('\n') if not l.startswith('\x01')]


def info(s, what):
    m = re.search('\x01' + what + r' (.*)', s)
    return [int(v) for v in m.group(1).split()] if m else None


def settle(t=0.7):
    time.sleep(t)


def click(w, col, row):
    xdo('mousemove', '--window', w, str(col * cw + cw // 2),
        str(row * chh + chh // 2))
    settle(0.15)
    xdo('click', '1')
    settle()


def line_of(text):
    """(row, line) of the first screen line with text in it, or (-1, '')."""
    for y, l in enumerate(rows_of(screen())):
        if text in l:
            return y, l
    return -1, ''


def value_col(label):
    """The row and the column of the value of the field of a panel of the
    Editor: the label, the colon and one space come before it."""
    y, l = line_of(label + ':')
    return y, l.index(label + ':') + len(label) + 2


def value_of(label):
    """The text of the line of the field, from its value to the frame."""
    y, l = line_of(label + ':')
    c = l.index(label + ':') + len(label) + 2
    return l[c:].rstrip('║ ').replace('·', '').strip()


def grid(name):
    global cw, chh
    g = info(wait(lambda s: info(s, 'grid') is not None), 'grid')
    cw, chh = g[2], g[3]


def start_stred():
    path = os.path.join(tmp, 'p.doc')
    open(path, 'wb').write(HEADER + b'*B0' + CRLF + b'S' + CRLF + b'T' +
        b'Hello world.' + EOL + b'\x00' + CRLF + b'*E' + CRLF)
    p = start([os.path.join(bindir, 'stred'), '-H', helpf, path])
    w = win('stred')
    xdo('windowfocus', w)
    settle()
    wait(lambda s: 'Hello world' in s)
    grid('stred')

    return p, w


try:
    # ---- the Preview Document panel of the Editor -------------------------
    p, w = start_stred()
    for k in ('F12', 'p', 'p', 'Return'):
        key(w, k)
        settle(0.5)
    wait(lambda s: 'Preview Document' in s)
    check('the Preview Document panel is open', 'Preview Document' in screen(),
          screen())
    key(w, 'Down')
    settle(0.3)
    typ(w, 'hello')
    settle()
    check('typing goes to the field that has the focus',
          value_of('Preview from Section') == 'hello',
          value_of('Preview from Section'))
    y, c = value_col('Preview from Section')
    click(w, c + 2, y)
    typ(w, 'Z')
    settle()
    check('a click in the text puts the cursor at the character clicked',
          value_of('Preview from Section') == 'heZllo',
          value_of('Preview from Section'))
    click(w, c + 30, y)
    typ(w, 'Q')
    settle()
    check('a click right of the text puts the cursor at the end of it',
          value_of('Preview from Section') == 'heZlloQ',
          value_of('Preview from Section'))
    y2, c2 = value_col('Watermark Text')
    click(w, c2 + 5, y2)
    typ(w, 'wm')
    settle()
    check('a click in another edit field gives it the focus',
          value_of('Watermark Text') == 'wm' and
          value_of('Preview from Section') == 'heZlloQ',
          (value_of('Watermark Text'), value_of('Preview from Section')))
    y3, l3 = line_of('to Section:')
    xl = l3.index('to Section:')
    click(w, xl + 2, y3)
    typ(w, 'T')
    settle()
    check('a click on the label of a field gives it the focus',
          value_of('to Section') == 'T', value_of('to Section'))
    y4, c4 = value_col('Preview Title Page?')
    click(w, c4 + 1, y4)
    check('a click on a field of choices that has no focus gives only the '
          'focus', value_of('Preview Title Page?') == '[Yes]',
          value_of('Preview Title Page?'))
    click(w, c4 + 1, y4)
    check('a second click on its value gives the next entry, as the space '
          'bar does', value_of('Preview Title Page?') == '[No]',
          value_of('Preview Title Page?'))
    click(w, 2, 2)
    s = screen()
    check('a click outside the panel does nothing: it stays as it was',
          'Preview Document' in s and value_of('to Section') == 'T' and
          value_of('Preview Title Page?') == '[No]', flat(s)[:200])
    p.terminate()
    p.wait(60)

    # ---- the Search panel of the Editor ----------------------------------
    p, w = start_stred()
    key(w, 'F9')
    wait(lambda s: 'Search for' in s)
    typ(w, 'ab')
    settle()
    y, c = value_col('Search for')
    click(w, c + 1, y)
    typ(w, 'X')
    settle()
    check('Search: a click in the text puts the cursor at the character '
          'clicked', value_of('Search for') == 'aXb',
          value_of('Search for'))
    y, c = value_col('Match Case')
    click(w, c + 1, y)
    click(w, c + 1, y)
    check('Search: two clicks on Match Case change it to Yes',
          value_of('Match Case') == '[Yes]', value_of('Match Case'))
    p.terminate()
    p.wait(60)

    # ---- the prompt of Go To Position -------------------------------------
    p, w = start_stred()
    for k in ('F12', 't', 'f', 'Right', 'Right', 'Right', 'Return', 'Down',
              'Down', 'Down', 'Down', 'Down', 'Return'):
        key(w, k)
        settle(0.4)
    wait(lambda s: 'Go To Position' in s)
    typ(w, '123')
    settle()
    y, l = line_of('123')
    c = l.index('123')
    click(w, c + 1, y)
    typ(w, '9')
    settle()
    y, l = line_of('1923')
    check('Go To Position: a click in the text puts the cursor at the '
          'character clicked', y >= 0, flat(screen())[:200])
    p.terminate()
    p.wait(60)

    # ---- the Setup panel of the Document Manager --------------------------
    p = start([os.path.join(bindir, 'str'), '-H', helpf], cwd=tmp)
    w = win('str')
    xdo('windowfocus', w)
    settle()
    wait(lambda s: info(s, 'grid') is not None)
    grid('str')
    for k in ('End', 'Up', 'Return'):
        key(w, k)
        settle(0.5)
    wait(lambda s: 'Backups Kept' in s)
    y, l = line_of('Autosave Interval')
    c = l.index('120')
    click(w, c + 1, y)
    typ(w, '9')
    settle()
    y, l = line_of('Autosave Interval')
    check('Setup: a click in the text puts the cursor at the character '
          'clicked', '1920' in l, l)
    y, l = line_of('Autosave:')
    c = l.index('Yes')
    click(w, c, y)
    y, l = line_of('Autosave:')
    check('Setup: a click on a field of choices gives only the focus',
          'Yes' in l, l)
    click(w, c, y)
    y, l = line_of('Autosave:')
    check('Setup: a second click on the value gives the next entry',
          'No' in l[l.index('Autosave:'):l.index('Autosave:') + 20], l)
    y, l = line_of('Window Rows')
    t = l.index('Terminal:') + len('Terminal:') + 1
    click(w, t + 1, y)
    typ(w, '24')
    settle()
    y, l = line_of('Window Rows')
    check('Setup: a click in the second field of a row of two chooses it',
          'Terminal: 24' in l, l)
    # The page of the rules of the Writing Aids (W145): PgDn goes to it.
    key(w, 'Next')
    settle(0.5)
    wait(lambda s: 'Doubled Words:' in s)
    y, l = line_of('Doubled Words:')
    c = l.index('Yes')
    click(w, c, y)
    y, l = line_of('Doubled Words:')
    check('Setup, Writing Aids: a click on a rule gives only the focus',
          'Yes' in l[l.index('Doubled Words:'):l.index('Doubled Words:') + 24],
          l)
    click(w, c, y)
    y, l = line_of('Doubled Words:')
    check('Setup, Writing Aids: a second click on the value takes No',
          'No' in l[l.index('Doubled Words:'):l.index('Doubled Words:') + 24],
          l)
    p.terminate()
    p.wait(60)
finally:
    for q in procs:
        if q.poll() is None:
            q.terminate()
    xvfb.terminate()
    shutil.rmtree(tmp, ignore_errors=True)

print('xmousefield: %d failure(s)' % fails)
sys.exit(1 if fails else 0)
