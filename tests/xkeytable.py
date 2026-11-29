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

"""Every keycap of a table is drawn in the X11 version.  The table is the
one of the section xfce4-terminal of Getting Started (the sources of the
manual), which has a keycap at the start of its first column and another one
at the start of its third column in the same lines.  The keycaps are drawn
by the window from the cells of the lines (a box around the legend), with no
picture and no LaTeX job.  The window used to give the pictures to the
display once for each line and token only, so that the keycap of the third
column, which has the same token number as the one of the first column, was
taken for the same picture and left out.  The test makes the document with
the generator of the manual, opens it under Xvfb with a PATH that has no
program at all (no picture can be made), and checks that every legend of the
table is on the screen with the box of a keycap around it (the pixel of the
top line of the box differs from the pixel above it).  The word Strata of the
header of the table is a picture, which cannot be made without LaTeX, and is
not looked at."""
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

fails = 0
procs = []
tmp = tempfile.mkdtemp()
dump = os.path.join(tmp, 'dump')
shotdir = os.environ.get('KEYCAP_SHOTS')


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def table_source():
    """The lines of the first table that follows the heading xfce4-terminal
    in the sources of the manual, as a source of its own."""
    lines = open(os.path.join(root, 'manual', 'src', 'gs-need.src'),
                 encoding='ascii').read().split('\n')
    at = lines.index('.h3 xfce4-terminal [term-xfce4]')
    start = next(i for i in range(at, len(lines))
                 if lines[i].startswith('.table '))
    end = next(i for i in range(start, len(lines)) if lines[i] == '.end')
    return '.doc Keycap table\n.h1 Keycaps\n' + '\n'.join(
        lines[start:end + 1]) + '\n'


def make_document(path):
    src = os.path.join(tmp, 'table.src')
    text = table_source()
    open(src, 'w', encoding='ascii').write(text)
    r = subprocess.run([sys.executable, '-I', '-B',
                        os.path.join(root, 'manual', 'mkmanual.py'), src, path],
                       capture_output=True, text=True, timeout=600)
    return (r.returncode, r.stdout + r.stderr,
            re.findall(r'\{k:([^}]*)\}', text))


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


def start(doc, path_dirs=None):
    dfd_r, dfd_w = os.pipe()
    xvfb = subprocess.Popen(['Xvfb', '-noreset', '-displayfd', str(dfd_w),
        '-screen', '0', '1280x1400x24'], stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, pass_fds=(dfd_w,))
    procs.append(xvfb)
    os.close(dfd_w)
    num = b''
    while not num.endswith(b'\n'):
        chunk = os.read(dfd_r, 16)
        if not chunk:
            return None, None, None
        num += chunk
    os.close(dfd_r)
    disp = ':' + num.decode().strip()
    if os.path.exists(dump):
        os.remove(dump)
    env = dict(os.environ, DISPLAY=disp, STRATA_X11_DUMP=dump,
        STRATA_HOME=os.path.join(tmp, 'home' + disp[1:]),
        XDG_CONFIG_HOME=os.path.join(tmp, 'cfg' + disp[1:]),
        XDG_CACHE_HOME=os.path.join(tmp, 'cache' + disp[1:]),
        SHELL='/bin/true')
    if path_dirs is not None:
        env['STRATA_PROGRAM_DIRS'] = path_dirs
    p = subprocess.Popen([os.path.join(bindir, 'stred'), doc],
        env=dict(env, PATH='/nonexistent'),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    procs.append(p)
    w = []
    for _ in range(100):
        w = subprocess.run(['xdotool', 'search', '--name', '^stred$'],
            env=env, capture_output=True, text=True,
                timeout=600).stdout.split()
        if w:
            break
        time.sleep(0.1)

    return p, (w[0] if w else None), env


def shot(w, env, name):
    data = subprocess.run(['xwd', '-silent', '-id', w], env=env,
        capture_output=True, timeout=600).stdout
    if shotdir:
        os.makedirs(shotdir, exist_ok=True)
        shots.xwd_to_png(data, os.path.join(shotdir, name + '.png'))

    return data


try:
    doc = os.path.join(tmp, 'table.doc')
    code, out, legends = make_document(doc)
    nkeys = len(legends)
    check('the generator makes the document of the table', code == 0 and
          os.path.exists(doc) and nkeys >= 20, out)
    p, w, env = start(doc)
    check('the window opens', w is not None)
    s = ''
    end = time.time() + 240
    while w is not None and time.time() < end:
        s = screen()
        if s and re.search(r'\x01grid ', s) and \
                all((' %s ' % l) in s.split('\x01')[0] for l in legends):
            break
        time.sleep(0.5)
    time.sleep(1.0)
    s = screen()
    text = s.split('\x01')[0]
    m = re.search(r'\x01grid (\d+) (\d+) (\d+) (\d+)', s)
    cw, chh = int(m.group(3)), int(m.group(4))
    pic = Pic(shot(w, env, 'keytable'))
    missing = []
    flat = []
    for l in legends:
        found = 0
        for y, r in enumerate(text.split('\n')):
            at = r.find(' %s ' % l)
            while at >= 0:
                xm = (at + 1) * cw + cw // 2
                found += 1
                if pic.px(xm, y * chh + 1) == pic.px(xm, y * chh):
                    flat.append((l, y, at))
                at = r.find(' %s ' % l, at + 1)
        if found == 0:
            missing.append(l)
    check('every keycap of the table is on the screen (%d legends)' % nkeys,
          not missing, missing)
    check('the box of every keycap of the table is drawn', not flat, flat)
    if p is not None:
        p.terminate()
        p.wait(timeout=60)
finally:
    for p in procs:
        if p.poll() is None:
            p.terminate()
    shutil.rmtree(tmp, ignore_errors=True)

print('xkeytable: %d failures' % fails)
sys.exit(1 if fails else 0)
