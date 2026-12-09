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


"""The outline of the marker that the cursor is on is not drawn over a panel.
When the cursor is on a marker that is drawn as a picture (here the LaTeX
marker with the text \\strata, as on the title page of the Writing Tools
Tutorial) the X11 version draws a box around the whole picture.  A panel that
opens over the picture (here the list of the key bindings, Shift-F1) hides the
picture, and the box must go with it: before the change the box was drawn on
top of the panel.  The test

  (a) takes a picture of the window with the cursor on the marker and finds
      the pixels of the outline (the color of the cursor, where the window
      without the cursor has another color);
  (b) opens the list of the key bindings with Shift-F1 and checks that the
      pixels of the outline that lie under the panel are not in the color of
      the outline any more;
  (c) closes the list with Esc and checks that the outline is drawn again.

The picture of the marker is made by LaTeX, so the test needs pdflatex, and it
waits for the end of the job (the busy answer of the dump) with a limit.  With
CURSORBOX_SHOTS set to a directory the pictures are kept there as PNG files."""
import sys as _s; _s.dont_write_bytecode = True
import os, re, sys, time, shutil, struct, subprocess, tempfile
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bindir = os.environ.get('XBIN', os.path.join(os.environ.get('STRATA_BUILD_DIR',
    ''), 'x11'))
for tool in ('Xvfb', 'xdotool', 'xwd', 'pdflatex', 'pdftoppm'):
    if not shutil.which(tool):
        print('SKIP: %s not installed' % tool)
        sys.exit(0)
if not os.path.exists(os.path.join(bindir, 'stred')):
    print('SKIP: run `make x11` first')
    sys.exit(0)

sys.path.insert(0, os.path.join(root, 'manual'))
import shots

LIMIT = 120
CRLF = b'\r\n'
EOL = b'\x1d'
HEADER = (b'*R3' + CRLF + b'MR1001' + CRLF + b'PP\\1\\\x00' + CRLF +
          b'P1C33' + CRLF + b'FHA1' + CRLF + b'FTT5' + CRLF +
          b'DP0,8500,11000' + CRLF)
fails = 0
procs = []
tmp = tempfile.mkdtemp(prefix='cb')
dump = os.path.join(tmp, 'dump')
shotdir = os.environ.get('CURSORBOX_SHOTS')


def cleanup():
    for p in procs:
        if p.poll() is None:
            p.terminate()
            p.wait(timeout=60)
    xvfb.terminate()
    xvfb.wait(timeout=60)
    shutil.rmtree(tmp, ignore_errors=True)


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


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def document():
    """One block that starts with the marker, as the title page does."""
    text = (b'\x1341(S' + CRLF + b'T\\strata' + EOL + b'\x00' + CRLF +
            b'\x13)' + b' is the first character of the block.' + EOL)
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


def shot(w, env, name):
    data = subprocess.run(['xwd', '-silent', '-id', w], env=env,
        capture_output=True, timeout=600).stdout
    if shotdir:
        os.makedirs(shotdir, exist_ok=True)
        shots.xwd_to_png(data, os.path.join(shotdir, name + '.png'))
    return Pic(data)


def keys(w, env, *names):
    """Send keys to the window w.  A function key, with or without Shift,
    Ctrl or Alt, goes by its keycode through XTest (manual/xk.py), because
    xdotool adds a stray Alt to a function key on a display whose keymap has
    the function keys at several levels, and the key list then does not open;
    the other keys go by xdotool."""
    for n in names:
        if re.match(r'^((shift|ctrl|alt)\+)*F\d+$', n):
            subprocess.run(['xdotool', 'windowfocus', w], env=env,
                timeout=600)
            subprocess.run([sys.executable, '-I', '-B',
                os.path.join(root, 'manual', 'xk.py')] +
                n.replace('F', 'F').split('+'), env=env, timeout=600)
        else:
            subprocess.run(['xdotool', 'key', '--window', w, n], env=env,
                timeout=600)
    time.sleep(0.8)


def busy_zero(s):
    m = re.search(r'draws (\d+) busy (\d+)', s)
    return m is not None and m.group(2) == '0'


def main():
    doc = os.path.join(tmp, 'c.doc')
    open(doc, 'wb').write(document())
    env = dict(os.environ, DISPLAY=disp, STRATA_X11_DUMP=dump,
        STRATA_X11_SIZE='16', STRATA_HOME=os.path.join(tmp, 'home'),
        XDG_CONFIG_HOME=os.path.join(tmp, 'cfg'),
        XDG_CACHE_HOME=os.path.join(tmp, 'cache'), SHELL='/bin/true')
    p = subprocess.Popen([os.path.join(bindir, 'stred'), doc], env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    procs.append(p)
    w = None
    end = time.time() + LIMIT
    while time.time() < end and not w:
        w = subprocess.run(['xdotool', 'search', '--name', '^stred$'],
            env=env, capture_output=True, text=True,
                timeout=600).stdout.split()
        time.sleep(0.2)
    check('the Editor window is there', bool(w))
    if not w:
        return
    w = w[0]
    end = time.time() + LIMIT
    while time.time() < end and not busy_zero(screen()):
        time.sleep(0.3)
    time.sleep(1.0)
    s = screen()
    m = re.search(r'\x01grid (\d+) (\d+) (\d+) (\d+)', s)
    cw, chh = int(m.group(3)), int(m.group(4))
    # The cursor goes away from the marker and back, so that two pictures
    # tell the outline from the rest.
    keys(w, env, 'ctrl+Home', 'Down')
    away = shot(w, env, 'cursorbox-0-away')
    keys(w, env, 'ctrl+Home')
    on = shot(w, env, 'cursorbox-1-on')
    cur = re.search(r'\x01cursor (-?\d+) (-?\d+) (-?\d+)', screen())
    check('the cursor is on the first cell of the block',
          cur is not None and int(cur.group(1)) == 0)
    # (a) The pixels that the outline added: the window with the cursor on
    # the marker and the window without it differ in the first rows.
    area = (0, 0, 14 * cw, 6 * chh)
    outline = []
    for y in range(area[1], area[3]):
        for x in range(area[0], area[2]):
            if on.px(x, y) != away.px(x, y):
                outline.append((x, y, on.px(x, y)))
    check('the cursor on the marker draws pixels of an outline',
          len(outline) > 20, len(outline))
    if len(outline) <= 20:
        return
    colors = {}
    for x, y, c in outline:
        colors[c] = colors.get(c, 0) + 1
    box_color = max(colors, key=colors.get)
    box_px = [(x, y) for x, y, c in outline if c == box_color]
    # (b) The list of the key bindings opens over the marker.
    keys(w, env, 'shift+F1')
    panel = shot(w, env, 'cursorbox-2-panel')
    txt = screen().split('\x01')[0].split('\n')
    check('the list of the key bindings is open',
          any('Key' in row and 'inding' in row for row in txt[:8]), txt[:6])
    # The pixels of the outline that lie inside the panel: the panel has
    # taken the cells, so the cell under the pixel is not the marker's.
    left = [(x, y) for x, y in box_px if panel.px(x, y) == box_color]
    check('no pixel of the outline is drawn over the panel', not left,
          'pixels in the color of the outline: %d of %d' %
          (len(left), len(box_px)))
    # (c) After Esc the outline is back.
    keys(w, env, 'Escape')
    back = shot(w, env, 'cursorbox-3-back')
    same = sum(1 for x, y in box_px if back.px(x, y) == box_color)
    check('after the panel is closed the outline is drawn again',
          same == len(box_px), (same, len(box_px)))
    p.terminate()


try:
    main()
finally:
    cleanup()

print('xcursorbox: %d failures' % fails)
sys.exit(1 if fails else 0)
