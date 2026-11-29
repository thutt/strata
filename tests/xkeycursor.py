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

"""The cursor on a keycap in the X11 version (W123).  A keycap is one
character of the document and many cells of the screen, and the cursor is on
its first cell.  That cell must not be drawn as a keycap of one cell: the
keycap must stay whole, and the cursor covers the entire keycap.  The test
puts the cursor on the first keycap of a line (and on a keycap in the middle
of a line), takes the picture of the keycap and checks, in the Xft branch and
in the branch of the fonts of the server, that

  (a) no vertical line of a box is drawn inside the keycap: the pixels at the
      right edge of the first cell, in the rows of the box, are the pixels
      of the interior and not of the line of a box;
  (b) the box is whole: the top line is drawn on the first cell, on the
      middle cells and on the last cell;
  (c) the cursor covers the entire keycap: the interior has the color of the
      cursor in the first cell and in the last cell;
  (d) when the cursor leaves the keycap the picture of the keycap is the
      picture that it had before the cursor came: the keycap is not left in
      the colors of the cursor.

With KEYCURSOR_SHOTS set to a directory the pictures are kept there as PNG
files, so that a person can look at them."""
import sys as _s; _s.dont_write_bytecode = True
import os, re, sys, time, shutil, struct, subprocess, tempfile
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bindir = os.environ.get('XBIN', os.path.join(os.environ.get('STRATA_BUILD_DIR',
    ''), 'x11'))
for tool in ('Xvfb', 'xdotool', 'xwd'):
    if not shutil.which(tool):
        print('SKIP: %s not installed' % tool)
        sys.exit(0)
if not os.path.exists(os.path.join(bindir, 'stred')):
    print('SKIP: run `make x11` first')
    sys.exit(0)

sys.path.insert(0, os.path.join(root, 'manual'))
import shots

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
shotdir = os.environ.get('KEYCURSOR_SHOTS')
fails = 0
procs = []
CRLF = b'\r\n'
EOL = b'\x1d'
HEADER = (b'*R3' + CRLF + b'MR1001' + CRLF + b'PP\\1\\\x00' + CRLF +
          b'P1C33' + CRLF + b'FHA1' + CRLF + b'FTT5' + CRLF +
          b'DP0,8500,11000' + CRLF)
LEGENDS = ['Ctrl-S', 'F12', 'Right', 'Esc', 'Alt-Home', 'Ctrl-Shift-Z']
BETWEEN = ' to continue, then '


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def keycap(legend):
    return b'\x1337(1' + legend.encode() + b'\x00' + CRLF + b'\x13)'


def document():
    """One block, one line per legend, two keycaps in a line."""
    text = b''
    for leg in LEGENDS:
        text += (b'Press ' + keycap(leg) + BETWEEN.encode() +
                 keycap(leg) + b' again.' + EOL)
    return (HEADER + b'*B0' + CRLF + b'S' + CRLF + b'T' + text +
            b'\x00' + CRLF + b'*E' + CRLF)


def screen():
    try:
        return open(dump, encoding='utf-8').read()
    except OSError:
        return ''


class Pic:
    """The pixels of an xwd picture."""

    def __init__(self, data):
        h = struct.unpack('>25I', data[:100])
        self.off = h[0] + h[19] * 12
        self.w, self.h, self.bpl = h[4], h[5], h[12]
        self.data = data

    def px(self, x, y):
        i = self.off + y * self.bpl + x * 4
        return tuple(self.data[i:i + 3])


def start(size, xft):
    """Start the Editor on the document with an empty PATH."""
    if os.path.exists(dump):
        os.remove(dump)
    doc = os.path.join(tmp, 'k.doc')
    open(doc, 'wb').write(document())
    env = dict(os.environ, DISPLAY=disp, STRATA_X11_DUMP=dump,
        STRATA_X11_SIZE=str(size), STRATA_HOME=os.path.join(tmp, 'home'),
        XDG_CONFIG_HOME=os.path.join(tmp, 'cfg'),
        XDG_CACHE_HOME=os.path.join(tmp, 'cache'), SHELL='/bin/true')
    if not xft:
        env['STRATA_X11_XFT'] = '0'
    p = subprocess.Popen([os.path.join(bindir, 'stred'), doc],
        env=dict(env, PATH='/nonexistent'), stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL)
    procs.append(p)
    w = None
    for _ in range(100):
        w = subprocess.run(['xdotool', 'search', '--name', '^stred$'],
            env=env, capture_output=True, text=True,
                timeout=600).stdout.split()
        if w:
            break
        time.sleep(0.1)
    end = time.time() + 120
    while time.time() < end:
        s = screen()
        if s and LEGENDS[-1] in s:
            break
        time.sleep(0.3)
    time.sleep(1.0)
    return p, (w[0] if w else None), env


def keys(w, env, *names):
    for n in names:
        subprocess.run(['xdotool', 'key', '--window', w, n], env=env,
            timeout=600)
    time.sleep(0.6)


def cursor_of(s):
    m = re.search(r'\x01cursor (-?\d+) (-?\d+) (-?\d+)', s)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def shot(w, env, name):
    data = subprocess.run(['xwd', '-silent', '-id', w], env=env,
        capture_output=True, timeout=600).stdout
    if shotdir:
        os.makedirs(shotdir, exist_ok=True)
        shots.xwd_to_png(data, os.path.join(shotdir, name + '.png'))
    return Pic(data)


def region(pic, x0, y0, x1, y1):
    return [pic.px(x, y) for y in range(y0, y1) for x in range(x0, x1)]


def keycap_at(text_line, nth):
    """The first cell and the number of cells of the nth keycap of a line
    (the cells of a keycap are its legend with one blank on each side)."""
    found = []
    for leg in LEGENDS:
        at = 0
        while True:
            at = text_line.find(' %s ' % leg, at)
            if at < 0:
                break
            found.append((at, len(leg) + 2))
            at += 1
    found.sort()
    return found[nth] if nth < len(found) else None


def test_branch(label, xft):
    p, w, env = start(16, xft)
    s = screen()
    rows = s.split('\x01')[0].split('\n')
    m = re.search(r'\x01grid (\d+) (\d+) (\d+) (\d+)', s)
    cw, chh = int(m.group(3)), int(m.group(4))
    base = shot(w, env, 'keycursor-%s-0-none' % label)
    for what, line, nth, moves in (
            ('the first keycap of a line', 0, 0, ['Right'] * 6),
            ('the second keycap of a line', 1, 1,
             ['Down'] + ['Right'] * (6 + 1 + len(BETWEEN)))):
        # Back to the start of the document, then to the keycap.
        keys(w, env, 'ctrl+Home')
        keys(w, env, *moves)
        s = screen()
        cur = cursor_of(s)
        row = cur[1] if cur is not None else 0
        cap = keycap_at(rows[row], nth) if row < len(rows) else None
        check('%s, %s: the cursor is on the first cell of the keycap' %
              (label, what), cur is not None and cap is not None and
              cur[0] == cap[0], (cur, cap, rows[row:row + 1]))
        if cap is None or cur is None:
            continue
        first, n = cap
        pic = shot(w, env, 'keycursor-%s-%d-cursor' % (label, nth))
        y0 = row * chh
        # (a) No line of a box stands inside the keycap: the column of pixels
        # at the right edge of the first cell, in the rows of the box, is the
        # column of the interior.
        xa = (first + 1) * cw - 2
        xi = (first + 1) * cw - 4
        mid = [y0 + k for k in range(4, chh - 4)]
        inner = [pic.px(xa, y) for y in mid]
        beside = [pic.px(xi, y) for y in mid]
        check('%s, %s: no box is drawn on the first cell alone' %
              (label, what), inner == beside, (inner[:3], beside[:3]))
        # (b) The box is whole: its top line is on the first cell, on a
        # middle cell and on the last cell (the pixel of the top line is
        # not the pixel above it).
        bad = []
        for c in (first, first + n // 2, first + n - 1):
            xm = c * cw + cw // 2
            if pic.px(xm, y0 + 1) == pic.px(xm, y0):
                bad.append(c)
        check('%s, %s: the top line of the box is on the first, a middle '
              'and the last cell' % (label, what), not bad, bad)
        # (c) The cursor covers the entire keycap.
        inside_first = pic.px(first * cw + 3, y0 + chh // 2)
        inside_last = pic.px((first + n) * cw - 4, y0 + chh // 2)
        was = base.px(first * cw + 3, y0 + chh // 2)
        check('%s, %s: the interior is in the color of the cursor on the '
              'first and on the last cell' % (label, what),
              inside_first == inside_last and inside_first != was,
              (inside_first, inside_last, was))
        # (d) The keycap is as before when the cursor is gone.
        keys(w, env, 'ctrl+Home', 'Down', 'Down', 'Down', 'Down')
        after = shot(w, env, 'keycursor-%s-%d-after' % (label, nth))
        check('%s, %s: after the cursor left, the keycap is as it was' %
              (label, what),
              region(after, first * cw, y0, (first + n) * cw, y0 + chh) ==
              region(base, first * cw, y0, (first + n) * cw, y0 + chh),
              'the keycap keeps the colors of the cursor')
    p.terminate()
    p.wait(timeout=60)


try:
    test_branch('xft', True)
    test_branch('server', False)
finally:
    for p in procs:
        if p.poll() is None:
            p.terminate()
    xvfb.terminate()
    shutil.rmtree(tmp, ignore_errors=True)

print('xkeycursor: %d failures' % fails)
sys.exit(1 if fails else 0)
