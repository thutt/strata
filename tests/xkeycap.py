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

"""The keycaps of the X11 version are drawn by the window itself.  A keycap
of the standard look is its legend in a box with rounded corners, drawn from
the cells of the line: no LaTeX job is run for it, so that a screen with many
keycaps is complete at once, whatever the load of the machine (a job for
each keycap, one after the other, made a page of keycaps take minutes).  The
test opens a document with keycaps under Xvfb, with a PATH that has no
program at all (so that no picture can be made), and checks that no cell of
the screen is left for a picture, that every legend is on the screen and that
the box of every keycap is drawn: the pixel of the top line of the box is not
of the color of the pixel above it.  A document whose Keycap Format has a
Scale of its own still has pictures (made by LaTeX), which the second part
checks when pdflatex and pdftoppm are installed.  With KEYCAP_SHOTS set to a
directory the pictures of the window are kept there as PNG files, so that a
person can look at them."""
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
shotdir = os.environ.get('KEYCAP_SHOTS')
fails = 0
procs = []
CRLF = b'\r\n'
EOL = b'\x1d'
HEADER = (b'*R3' + CRLF + b'MR1001' + CRLF + b'PP\\1\\\x00' + CRLF +
          b'P1C33' + CRLF + b'FHA1' + CRLF + b'FTT5' + CRLF +
          b'DP0,8500,11000' + CRLF)
LEGENDS = ['Ctrl-S', 'F12', 'Right', 'Esc', 'Alt-Home', 'Ctrl-Shift-Z']


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def keycap(legend):
    return b'\x1337(1' + legend.encode() + b'\x00' + CRLF + b'\x13)'


def document(opts=b''):
    """One block, one line per keycap, the first character is plain text."""
    text = b''
    for leg in LEGENDS:
        text += (b'Press ' + keycap(leg) + b' to continue, then ' +
                 keycap(leg) + b' again.' + EOL)
    return (HEADER + opts + b'*B0' + CRLF + b'S' + CRLF + b'T' + text +
            b'\x00' + CRLF + b'*E' + CRLF)


def screen():
    try:
        return open(dump, encoding='utf-8').read()
    except OSError:
        return ''


def image_cells(s):
    """The cells of the screen text that an image covers."""
    rows = s.split('\x01')[0].split('\n')
    return {(y, x) for y, r in enumerate(rows) for x, c in enumerate(r)
            if c == '\ue000'}


def components(cells):
    """The runs of image cells of one row, as sets of cells: an image is
    one run in every row that it covers, and the images of two lines that
    touch must not be mixed up."""
    out = []
    for y in sorted({y for y, x in cells}):
        xs = sorted(x for yy, x in cells if yy == y)
        run = [xs[0]]
        for x in xs[1:]:
            if x == run[-1] + 1:
                run.append(x)
            else:
                out.append({(y, c) for c in run})
                run = [x]
        out.append({(y, c) for c in run})
    return out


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


def run(size, opts=b'', bare=True, want_images=False):
    """Start the Editor on the document and wait until the last legend is on
    the screen (and, for pictures, every keycap image); return the process,
    the window, the environment and the screen text.  With bare set the
    Editor has an empty PATH."""
    if os.path.exists(dump):
        os.remove(dump)
    doc = os.path.join(tmp, 'k.doc')
    open(doc, 'wb').write(document(opts))
    env = dict(os.environ, DISPLAY=disp, STRATA_X11_DUMP=dump,
        STRATA_X11_SIZE=str(size), STRATA_HOME=os.path.join(tmp, 'home'),
        XDG_CONFIG_HOME=os.path.join(tmp, 'cfg'),
        XDG_CACHE_HOME=os.path.join(tmp, 'cache' + str(size) +
        ('b' if bare else 'p')), SHELL='/bin/true')
    penv = dict(env, PATH='/nonexistent') if bare else env
    p = subprocess.Popen([os.path.join(bindir, 'stred'), doc], env=penv,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    procs.append(p)
    w = None
    for _ in range(100):
        w = subprocess.run(['xdotool', 'search', '--name', '^stred$'],
            env=env, capture_output=True, text=True,
                timeout=600).stdout.split()
        if w:
            break
        time.sleep(0.1)
    end = time.time() + 240
    s = ''
    while time.time() < end:
        s = screen()
        if s and LEGENDS[-1] in s:
            if not want_images or len(components(image_cells(s))) >= \
                    2 * len(LEGENDS):
                break
        time.sleep(0.3)
    time.sleep(1.0)
    return p, (w[0] if w else None), env, screen()


def shot(w, env, name):
    data = subprocess.run(['xwd', '-silent', '-id', w], env=env,
        capture_output=True, timeout=600).stdout
    if shotdir:
        os.makedirs(shotdir, exist_ok=True)
        shots.xwd_to_png(data, os.path.join(shotdir, name + '.png'))
    return data


try:
    for size in (12, 16, 20):
        p, w, env, s = run(size)
        text = s.split('\x01')[0]
        check('size %d: no cell of the screen is left for a picture' % size,
            not image_cells(s), s)
        check('size %d: every legend is on the screen' % size,
            all(('Press  %s  to' % leg) in text for leg in LEGENDS), text)
        m = re.search(r'\x01grid (\d+) (\d+) (\d+) (\d+)', s)
        cw, chh = int(m.group(3)), int(m.group(4))
        pic = Pic(shot(w, env, 'keycap-%d' % size))
        rows = text.split('\n')
        bad = []
        n = 0
        for y, r in enumerate(rows):
            for leg in LEGENDS:
                at = 0
                while True:
                    at = r.find(' %s ' % leg, at)
                    if at < 0:
                        break
                    n += 1
                    xm = (at + 1) * cw + cw // 2
                    if pic.px(xm, y * chh + 1) == pic.px(xm, y * chh):
                        bad.append((leg, y, at))
                    at += 1
        check('size %d: the box of every keycap is drawn (%d keycaps)' %
            (size, n), n == 2 * len(LEGENDS) and not bad, (n, bad))
        p.terminate()
        p.wait(timeout=60)
    if shutil.which('pdflatex') and shutil.which('pdftoppm'):
        p, w, env, s = run(16, b'OKS1500' + CRLF, bare=False,
            want_images=True)
        check('a Keycap Format with a Scale of its own has pictures',
            len(components(image_cells(s))) >= 2 * len(LEGENDS), s)
        p.terminate()
        p.wait(timeout=60)
finally:
    for p in procs:
        if p.poll() is None:
            p.terminate()
    xvfb.terminate()
    shutil.rmtree(tmp, ignore_errors=True)

print('xkeycap: %d failures' % fails)
sys.exit(1 if fails else 0)
