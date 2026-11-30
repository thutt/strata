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

"""The mouse and the windows in the X11 Editor (W124, W125): with a second
window open (the report of the Writing Aids, or the pane of a finding), a click
in the other window gives it the focus and puts the cursor there, as Ctrl-W
does; a click on the status line of the other window gives it the focus; a
click does not change the window while a highlight is open; and Ctrl-W goes
between the windows in every report that the Writing Aids open and in the pane
of a finding.  The Editor runs under Xvfb, the buttons and keys come from
xdotool, and the screen is the text that the program writes to
$STRATA_X11_DUMP.  The window with the focus has an arrow at the start of its
status line.  No printer is used.

    STRATA_BUILD_DIR=... python3 -I -B tests/xpane.py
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



CRLF = b'\r\n'
EOL = b'\x1d'
HEADER = (b'*R3' + CRLF + b'MR1001' + CRLF + b'PP\\1\\\x00' + CRLF +
          b'P1C33' + CRLF + b'FHA1' + CRLF + b'FTT5' + CRLF +
          b'DP0,8500,11000' + CRLF)
LINES = [b'In order to win we need a lot of luck.',
         b'The report was written by the committee.',
         b'We saw the the tree.']
# The sign of the focus is the arrow U+2192, or an asterisk when the font has no
# arrow, since the sets of marks keep the focus apart from the mark of the tab;
# the older triangle is kept for a font set by STRATA_MARKS=triangles.
ARROW = ('\u2192', '*', '►')


def rows_of(s):
    # The screen rows (without the lines that begin with the mark \x01).
    return [l for l in s.split('\n') if not l.startswith('\x01')]
def info(s, what):
    m = re.search('\x01' + what + r' (.*)', s)
    return [int(v) for v in m.group(1).split()] if m else None
def settle(t=0.7): time.sleep(t)
def move(w, col, row):
    xdo('mousemove', '--window', w, str(col * cw + cw // 2),
        str(row * chh + chh // 2))
def click(w, col, row):
    move(w, col, row); settle(0.15)
    xdo('click', '1')
    settle()
def stats(s):
    """The status lines of the windows: (row, has the focus, Pos)."""
    out = []
    for y, l in enumerate(rows_of(s)):
        if 'Attr:' in l:
            m = re.search(r'Pos:\s*(\d+)', l)
            out.append((y, l.startswith(ARROW), int(m.group(1)) if m else 0))
    return out
def focus(s):
    """0 or 1, the window that has the arrow; None when there is no arrow."""
    for i, (y, f, p) in enumerate(stats(s)):
        if f:
            return i
    return None
def two(s): return len(stats(s)) == 2
def pos(s, i): return stats(s)[i][2]
def write_doc(name):
    path = os.path.join(tmp, name)
    open(path, 'wb').write(HEADER + b'*B0' + CRLF + b'S' + CRLF + b'T' +
        b''.join(l + EOL for l in LINES) + b'\x00' + CRLF + b'*E' + CRLF)
    return path
def start_doc(name):
    global w, cw, chh
    p = start([os.path.join(bindir, 'stred'), '-H', helpf, write_doc(name)])
    w = win('stred')
    xdo('windowfocus', w); time.sleep(0.3)
    wait(lambda s: name in s); settle()
    g = info(screen(), 'grid'); cw = g[2]; chh = g[3]
    return p
def keys(*ks):
    for k in ks:
        key(w, k); settle(0.3)
def writing(*after):
    """F12, Tools, Writing, then the keys after."""
    key(w, 'F12'); settle(); typ(w, 'T'); settle(); typ(w, 'W'); settle()
    keys(*after)

KINDS = ['Report', 'Grades', 'Phrases', 'Sentences', 'Doubled']
try:
    # ---- the reports: Ctrl-W and the click --------------------------------
    for kind, name in enumerate(KINDS):
        p = start_doc('r%d.doc' % kind)
        writing(*(['Right'] * kind + ['Return', 'Return']))
        s = wait(two); settle(); s = screen()
        label = name + ' report: '
        check(label + 'the report window is open and has the focus',
              two(s) and focus(s) == 1, stats(s))
        top = stats(s)[1][0]
        key(w, 'ctrl+w'); settle()
        check(label + 'Ctrl-W goes to the document', focus(screen()) == 0,
              stats(screen()))
        key(w, 'ctrl+w'); settle()
        check(label + 'Ctrl-W goes back to the report', focus(screen()) == 1,
              stats(screen()))
        click(w, 5, 3)
        s = screen()
        check(label + 'a click in the text of the document gives it the '
              'focus', focus(s) == 0, stats(s))
        check(label + 'the click puts the cursor on the character (Pos 6)',
              pos(s, 0) == 6, stats(s))
        click(w, 3, top + 3)
        s = screen()
        check(label + 'a click in the text of the report gives it the focus',
              focus(s) == 1, stats(s))
        click(w, 20, 0)
        s = screen()
        check(label + 'a click on the status line of the document gives it '
              'the focus', focus(s) == 0, stats(s))
        click(w, 20, top)
        s = screen()
        check(label + 'a click on the status line of the report gives it the '
              'focus', focus(s) == 1, stats(s))
        p.terminate(); p.wait(60)

    # ---- a click in the window that has the focus keeps it ----------------
    p = start_doc('same.doc')
    writing('Right', 'Right', 'Right', 'Return', 'Return')
    s = wait(two); settle(); s = screen()
    top = stats(s)[1][0]
    click(w, 3, top + 3); click(w, 4, top + 4)
    s = screen()
    check('a click in the window of the focus keeps the focus',
          focus(s) == 1, stats(s))
    key(w, 'ctrl+w'); settle()
    click(w, 12, 2)
    s = screen()
    check('a click in the document, while it has the focus, keeps the focus '
          'and moves the cursor (Pos 13)',
          focus(s) == 0 and pos(s, 0) == 13, stats(s))

    # ---- a highlight keeps the window ---------------------------------------
    key(w, 'ctrl+x'); settle()
    click(w, 3, top + 3)
    s = screen()
    check('a click in the other window does not take the focus while a '
          'highlight is open', focus(s) == 0, stats(s))
    key(w, 'Escape'); settle()
    click(w, 3, top + 3)
    check('after Esc the click takes the focus again',
          focus(screen()) == 1, stats(screen()))
    p.terminate(); p.wait(60)

    # ---- the pane of a finding ----------------------------------------------
    p = start_doc('pane.doc')
    writing(*(['Right'] * 6 + ['Return', 'Return', 'Return']))
    settle(1.0)
    writing(*(['Right'] * 6 + ['Return', 'Down', 'Return']))
    settle(); key(w, 'ctrl+F12'); settle()
    s = wait(two); settle(); s = screen()
    check('finding: the pane is open and the document has the focus',
          two(s) and focus(s) == 0, stats(s))
    top = stats(s)[1][0]
    click(w, 3, top + 3)
    s = screen()
    check('finding: a click in the pane gives it the focus', focus(s) == 1,
          stats(s))
    key(w, 'a'); settle()
    check('finding: the pane cannot be changed',
          'The finding cannot be changed' in screen(), flat(screen())[:200])
    click(w, 5, 3)
    s = screen()
    check('finding: a click in the text gives it the focus and the cursor',
          focus(s) == 0, stats(s))
    key(w, 'ctrl+w'); settle()
    check('finding: Ctrl-W goes to the pane', focus(screen()) == 1,
          stats(screen()))
    p.terminate(); p.wait(60)

    # ---- two documents ------------------------------------------------------
    p = start_doc('win.doc')
    key(w, 'F12'); settle(); typ(w, 'E'); settle(); typ(w, 'W'); settle()
    keys('Return')
    s = screen()
    if not two(s):
        keys('Return')
        s = screen()
    check('two documents: the second window is open', two(s), flat(s)[:200])
    if two(s):
        f0 = focus(s)
        click(w, 5, stats(s)[1 - f0][0] + 3)
        check('two documents: a click in the other window gives it the '
              'focus', focus(screen()) == 1 - f0, stats(screen()))
    p.terminate(); p.wait(60)
finally:
    for q in procs:
        if q.poll() is None:
            q.terminate()
    xvfb.terminate()
    shutil.rmtree(tmp, ignore_errors=True)
print('xpane: %d failure(s)' % fails)
sys.exit(1 if fails else 0)
