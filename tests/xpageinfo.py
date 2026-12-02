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


"""The page display in the X11 Editor (docs/PAGE-DISPLAY.txt): the panels
that PgUp and PgDn move through show "Page N of M" at the right end of the
bottom border, as the terminal does.  The list of the key bindings and a panel
of a series (Global, Format) are walked page by page with the keys of the
window (the window has more rows than a Help topic has lines).  The Editor runs under Xvfb, the keys come from xdotool and
the screen is the text that the program writes to $STRATA_X11_DUMP.  No
printer is used."""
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



CRL = b'\r\n'
HEAD = (b'*R3' + CRL + b'MR1001' + CRL + b'PP\\1\\\x00' + CRL + b'P1C33' +
        CRL + b'FHA1' + CRL + b'FTT5' + CRL + b'DP0,8500,11000' + CRL)


def para(text):
    return b'T' + text + b'\x1d\x00' + CRL


def write(name, body):
    path = os.path.join(tmp, name)
    open(path, 'wb').write(HEAD + body + b'*E' + CRL)
    return path


def page(s):
    m = re.search(r'Page (\d+) of (\d+)', s)
    return (int(m.group(1)), int(m.group(2))) if m else None


def scroll(w, down, n=1):
    """Turn the wheel n notches over the window (button 5 is down)."""
    xdo('mousemove', '--window', w, '300', '200')
    time.sleep(0.2)
    for _ in range(n):
        xdo('click', '5' if down else '4')
        time.sleep(0.1)


DOC = write('one.doc', b'*B0' + CRL + b'S' + CRL +
            para(b'Alpha text of the page display test.') +
            para(b'Beta text follows.'))


def wait_page(w, n, limit=6.0):
    return wait(lambda s: page(s) and page(s)[0] == n, limit)


def walk(w, name, forward, back, ring, opener=None):
    """Go through every page of the panel that is open with the key that
    goes forward, then back one page, as the terminal test does."""
    s = wait(lambda s: page(s) is not None)
    pg = page(s)
    check('x11: %s shows Page 1 of M with M greater than 1' % name,
          pg is not None and pg[0] == 1 and pg[1] > 1, s)
    if pg is None:
        return
    m = pg[1]
    seen = [1]
    for n in range(2, m + 1):
        key(w, forward)
        s = wait_page(w, n)
        seen.append(page(s)[0] if page(s) else None)
    check('x11: %s: %s takes the number from 1 to %d' % (name, forward, m),
          seen == list(range(1, m + 1)), seen)
    key(w, forward)
    after = 1 if ring else m
    s = wait_page(w, after)
    check('x11: %s: one more %s %s' % (name, forward, 'goes to page 1' if
          ring else 'stays on page %d' % m), page(s) and page(s)[0] == after,
          s)
    key(w, back)
    want = m if ring else m - 1
    s = wait_page(w, want)
    check('x11: %s: %s goes back to page %d' % (name, back, want),
          page(s) and page(s)[0] == want and page(s)[1] == m, s)


try:
    p = start([os.path.join(bindir, 'stred'), '-H', helpf, DOC])
    w = win('stred')
    check('x11: the Editor shows the document', w and 'Alpha text' in screen(),
          screen())
    key(w, 'shift+F1')
    wait(lambda s: 'Key bindings' in s)
    walk(w, 'the list of the key bindings', 'Next', 'Prior', False)
    key(w, 'Escape')
    wait(lambda s: 'Key bindings' not in s)
    key(w, 'F12'); key(w, 'g'); key(w, 'Return')
    wait(lambda s: 'Global Format' in s)
    walk(w, 'Global, Format', 'Prior', 'Next', True)
    s = screen()
    check('x11: the display of a panel of a series is in the long form at '
          'the right end of the bottom border',
          re.search(r'PgUp/PgDn panels [\u2550]+ Page \d+ of \d+ '
                    r'[\u2550]*[\u255d]', s) is not None, s)
    key(w, 'Escape')
    wait(lambda s: 'Global Format' not in s)
    p.terminate(); p.wait(60)
finally:
    for q in procs:
        if q.poll() is None:
            q.terminate()
    xvfb.terminate()
    shutil.rmtree(tmp, ignore_errors=True)
print('xpageinfo: %d failure(s)' % fails)
sys.exit(1 if fails else 0)
