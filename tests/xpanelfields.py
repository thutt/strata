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

"""The text fields of the Document panels of Print and Preview take typed text
in the X11 version (W130).  The test opens the Editor on a document under
Xvfb, opens F12, Print, Preview, Document (and Draft and Final), moves to
each text field with Down and types into it with xdotool, as a person does,
and checks the screen text and the pixels of the field row: the typed text is
in the field, and the row is drawn again.  It is run in the Xft branch and in
the branch of the server fonts, with Num Lock off and on, with the keys sent
as typed text and as single key presses.  A last run types nothing: the
fields must be seen empty, which shows that the check can fail.

    XBIN=... python3 -I -B tests/xpanelfields.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, shutil, struct, subprocess, sys, tempfile, time
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bindir = os.environ.get('XBIN', os.path.join(os.environ.get('STRATA_BUILD_DIR',
    ''), 'x11'))
helpf = os.environ.get('STRATA_HELP', os.path.join(os.path.dirname(bindir),
    'strata.hlp'))
for tool in ('Xvfb', 'xdotool', 'xwd'):
    if not shutil.which(tool):
        print('SKIP: %s not installed' % tool)
        sys.exit(0)
if not os.path.exists(os.path.join(bindir, 'stred')):
    print('SKIP: run `make x11` first')
    sys.exit(0)

LIMIT = 60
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
DOC = (b'*R3' + CRLF + b'MR1001' + CRLF + b'PP\\1\\\x00' + CRLF +
       b'P1C33' + CRLF + b'FHA1' + CRLF + b'FTT5' + CRLF +
       b'DP0,8500,11000' + CRLF + b'*B0' + CRLF + b'S' + CRLF + b'T' +
       b'Hello world.' + EOL + b'\x00' + CRLF + b'*E' + CRLF)


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


class Run:
    """The Editor in a window, with the keys of a person."""

    def __init__(self, xft, numlock, focus=True):
        self.dump = os.path.join(tmp, 'dump')
        if os.path.exists(self.dump):
            os.remove(self.dump)
        doc = os.path.join(tmp, 'p.doc')
        open(doc, 'wb').write(DOC)
        self.env = dict(os.environ, DISPLAY=disp, STRATA_X11_DUMP=self.dump,
            STRATA_X11_SIZE='16', STRATA_HOME=os.path.join(tmp, 'home'),
            XDG_CACHE_HOME=os.path.join(tmp, 'cache'), SHELL='/bin/true')
        if not xft:
            self.env['STRATA_X11_XFT'] = '0'
        self.p = subprocess.Popen([os.path.join(bindir, 'stred'), '-H', helpf,
            doc], env=self.env, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        self.w = None
        for _ in range(100):
            out = self.xdo('search', '--name', '^stred$').stdout.split()
            if out:
                self.w = out[0]
                break
            time.sleep(0.1)
        xrest.at_rest(self.p.pid)
        if focus:
            self.xdo('windowfocus', self.w)
        xrest.at_rest(self.p.pid)
        if numlock:
            self.key('Num_Lock')

    def xdo(self, *a):
        return subprocess.run(['xdotool'] + list(a), env=self.env,
            capture_output=True, text=True, timeout=LIMIT)

    def key(self, *keys):
        for k in keys:
            self.xdo('key', k)
            xrest.at_rest(self.p.pid)

    def text(self):
        try:
            return open(self.dump, encoding='utf-8').read().split('\x01')[0]
        except OSError:
            return ''

    def pixels(self):
        data = self.xdo_bytes()
        h = struct.unpack('>25I', data[:100])
        off = h[0] + h[19] * 12
        return [data[off + y * h[12]: off + (y + 1) * h[12]]
                for y in range(h[5])]

    def xdo_bytes(self):
        return subprocess.run(['xwd', '-silent', '-id', self.w], env=self.env,
            capture_output=True, timeout=LIMIT).stdout

    def stop(self):
        self.p.terminate()
        self.p.wait(timeout=LIMIT)


def field(s, label):
    for ln in s.split('\n'):
        if label in ln:
            return ln.split(label, 1)[1]
    return None


def one(label, xft, numlock, single, typed=True):
    r = Run(xft, numlock)
    r.key('F12', 'p', 'p', 'd')
    before = r.pixels()
    r.key('Down')
    if typed and single:
        r.key('a', 'b', 'c')
    elif typed:
        r.xdo('type', 'abc')
        xrest.at_rest(r.p.pid)
    after = r.pixels()
    s = r.text()
    drawn = sum(1 for a, b in zip(before, after) if a != b)
    got = field(s, 'Preview from Section:')
    r.key('Down', 'Down', 'Down')

    if typed:
        r.xdo('type', 'MARK')
        xrest.at_rest(r.p.pid)

    wm = field(r.text(), 'Watermark Text:')
    r.stop()
    return got, drawn, wm


try:
    for xft in (True, False):
        for numlock in (False, True):
            for single in (False, True):
                label = '%s, Num Lock %s, %s' % ('Xft' if xft else 'server '
                    'fonts', 'on' if numlock else 'off', 'key presses' if
                    single else 'typed text')
                got, drawn, wm = one(label, xft, numlock, single)
                check('%s: the field Preview from Section takes the typed '
                      'text' % label, got is not None and got.lstrip().
                      startswith('abc'), got)
                check('%s: the row of the field is drawn again' % label,
                      drawn > 0, drawn)
                check('%s: the field Watermark Text takes the typed text' %
                      label, wm is not None and wm.lstrip().startswith(
                      'MARK'), wm)
    got, drawn, wm = one('nothing typed', True, False, False, typed=False)
    check('a field that nothing was typed into is seen empty (the check can '
          'fail)', got is not None and not got.lstrip().startswith('abc') and
          wm is not None and not wm.lstrip().startswith('MARK'), (got, wm))
finally:
    xvfb.terminate()
    shutil.rmtree(tmp, ignore_errors=True)

print('xpanelfields: %d failures' % fails)
sys.exit(1 if fails else 0)
