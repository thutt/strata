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

"""A missing TeX program or file is an error condition of the Editor
(docs/MISSING-TOOLS.txt), in the X11 window.

The Editor runs under Xvfb on a document with two LaTeX markers, a key cap
with a look of its own, an equation and a picture, with folders of stand-in
programs (STRATA_PROGRAM_DIRS, which a release build never reads).  The
decisive stand-in is a pdflatex and a latex that start the real programs
with a search path for TeX files from which the class is left out: the true
failure of an install without the extras, "File `standalone.cls' not found".
Checked for each case: the lines are drawn as pictures or as text (never as
noise: the bands of a picture of three colors are counted in the pixels of
the window), the message on the message line and in the log names the
program or the file, its package and what is lost, once for each item and
not for each marker, the marker shows the first line of the TeX error when
the cursor is on it, a failure that a missing item caused is not kept in the
cache, and after the item is there again the same cache gives the pictures.
The pictures are also checked at the depths 16 and 30 of the display (the
masks of the visual are used, not one layout), and a display that has no
TrueColor visual draws the text and says why.

    STRATA_BUILD_DIR=... python3 -I -B tests/xtexmissing.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, re, shutil, socket, struct, subprocess, sys, tempfile, time, zlib
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import xrest

bindir = os.environ.get('XBIN', os.path.join(os.environ.get(
    'STRATA_BUILD_DIR', ''), 'x11'))
for tool in ('Xvfb', 'xdotool', 'xwd', 'pdflatex', 'pdftoppm', 'pdfinfo',
             'latex', 'dvipng', 'kpsewhich'):
    if not shutil.which(tool):
        print('SKIP: %s not installed' % tool)
        sys.exit(0)
if not os.path.exists(os.path.join(bindir, 'stred')):
    print('SKIP: run `make x11` first')
    sys.exit(0)


def kpse(name):
    return subprocess.run(['kpsewhich', name], capture_output=True,
        text=True, timeout=120).stdout.strip()


ARTICLE = kpse('article.cls')
LATEX_TREE = os.path.dirname(os.path.dirname(ARTICLE)) if ARTICLE else ''
if not os.path.isdir(os.path.join(LATEX_TREE, 'standalone')) or \
        not os.path.isdir(os.path.join(LATEX_TREE, 'extsizes')):
    print('SKIP: the TeX tree has no standalone and extsizes folders')
    sys.exit(0)
TEX_TREE = os.path.dirname(LATEX_TREE)
# Only the folder of Latin Modern: where one tree holds all of TeX, its parent
# would hold the files that a run leaves out.
LM_TREE = os.path.dirname(kpse('lmodern.sty'))
BASE_ONLY = ('base', 'graphics', 'tools', 'amsmath', 'amsfonts', 'xcolor',
             'psnfss', 'graphics-cfg', 'graphics-def', 'l3kernel',
             'l3packages', 'latexconfig', 'babel', 'cm', 'preview')

tmp = tempfile.mkdtemp(prefix='xtm')
fails = 0
procs = []
xvfbs = []
CRLF = b'\r\n'
EOL = b'\x1d'
HEADER = (b'*R3' + CRLF + b'MR1001' + CRLF + b'PP\\1\\\x00' + CRLF +
          b'P1C33' + CRLF + b'FHA1' + CRLF + b'FTT5' + CRLF +
          b'DP0,8500,11000' + CRLF + b'OKS1500' + CRLF)
IMAGE_CELL = '\ue000'


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def start_xvfb(depth):
    """An X server of the depth; returns its display name."""
    r, w = os.pipe()
    p = subprocess.Popen(['Xvfb', '-noreset', '-displayfd', str(w),
        '-screen', '0', '1280x800x%d' % depth], stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, pass_fds=(w,))
    os.close(w)
    num = b''
    while not num.endswith(b'\n'):
        c = os.read(r, 16)
        if not c:
            os.close(r)
            return None
        num += c
    os.close(r)
    xvfbs.append(p)
    return ':' + num.decode().strip()


def marker(text):
    return (b'\x1341(S' + CRLF + b'T' + text.encode() + b'\x00' + CRLF +
            b'\x13)')


def bands_png(path):
    """A picture of three bands, red, green and blue, 120 by 40 pixels."""
    w, h = 120, 40
    rows = b''
    for y in range(h):
        row = b''
        for x in range(w):
            row += bytes([(255, 0, 0), (0, 255, 0), (0, 0, 255)][x // 40])
        rows += b'\x00' + row

    def chunk(k, d):
        c = struct.pack('>I', len(d)) + k + d
        return c + struct.pack('>I', zlib.crc32(k + d) & 0xffffffff)
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB',
            w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows)) +
            chunk(b'IEND', b''))


def document():
    """Five lines, each starts with its tag: two LaTeX markers (01, 02), a
    key cap with a Scale of its own (03), an equation (04), a picture (05)."""
    body = b'01 ' + marker('\\LaTeX{}') + b' end' + EOL
    body += b'02 ' + marker('$\\alpha+\\beta$') + b' end' + EOL
    body += b'03 Press \x1337(1Ctrl-S\x00' + CRLF + b'\x13) end' + EOL
    body += (b'04 eq \x139(S' + CRLF + b'Tx^2+y^2\x00' + CRLF + b'\x13) end' +
             EOL)
    body += (b'05 pic \x1325(1picture.png\x00' + CRLF + b'22000' + CRLF +
             b'\x13) end' + EOL)
    return (HEADER + b'*B0' + CRLF + b'S' + CRLF + b'T' + body + b'\x00' +
            CRLF + b'*E' + CRLF)


def wrapper(path, body):
    with open(path, 'w') as f:
        f.write('#!/bin/sh\n' + body)
    os.chmod(path, 0o755)


def texinputs(keep):
    """The line of a wrapper that limits the search path of TeX files to
    the folders of the tree that keep names (all but the ones left out)."""
    parts = ['.'] + [os.path.join(LATEX_TREE, d) + '//' for d in keep] + [
        os.path.join(TEX_TREE, 'generic') + '//', os.path.join(TEX_TREE,
        'plain') + '//', LM_TREE + '//']
    return 'TEXINPUTS=%s\nexport TEXINPUTS\n' % ':'.join(parts)


PROBE = (r'\documentclass[12pt]{extarticle}' + '\n' +
         r'\usepackage[T1]{fontenc}\usepackage[utf8]{inputenc}' + '\n' +
         r'\usepackage{lmodern,textcomp,pmboxdraw,amsmath,amssymb}' + '\n' +
         r'\usepackage[normalem]{ulem}\usepackage{graphicx}' + '\n' +
         r'\usepackage{adjustbox,xcolor,tikz,longtable,setspace,needspace}' +
         '\n' + r'\usepackage{atbegshi,xspace,lscape,pdflscape,fancyhdr,multicol,'
         r'array}' + '\n' + r'\begin{document}x\end{document}' + '\n')
_needed = []


def needed_folders():
    """The folders of the LaTeX tree that the documents of the Editor load
    files from: a run of LaTeX on a document with the packages of its
    preamble, with the files that it read recorded.  A search path of only
    these folders is short.  One of every folder of the tree but one is
    thousands of elements, and a run of LaTeX then takes seconds on a system
    where the search of a path is slow (OpenBSD), more than the limit of the
    Editor."""
    if not _needed:
        d = os.path.join(tmp, 'probe')
        os.makedirs(d, exist_ok=True)

        with open(os.path.join(d, 'probe.tex'), 'w') as f:
            f.write(PROBE)

        seen = set()

        # The programs that make the pictures are latex and pdflatex.
        for program in ('latex', 'pdflatex'):
            subprocess.run([program, '-recorder', '-interaction=nonstopmode',
                            'probe.tex'], cwd=d, capture_output=True,
                           timeout=600)

            with open(os.path.join(d, 'probe.fls')) as f:
                for line in f:
                    if line.startswith('INPUT ') and LATEX_TREE + '/' in line:
                        rest = line.split(LATEX_TREE + '/', 1)[1]
                        seen.add(rest.split('/', 1)[0])

        _needed.extend(sorted(seen))

    return _needed


def folder(name, drop=(), leave_out=None, base_only=False, truncate=False):
    """A folder of stand-in programs: every real program that the Editor
    uses, except those in drop.  leave_out is the folder of the TeX tree
    whose files TeX does not find (standalone, extsizes); base_only leaves
    only the folders of an install without the extras; truncate makes a
    pdftoppm that writes half of its picture."""
    d = os.path.join(tmp, 'progs-' + name)
    os.makedirs(d, mode=0o755, exist_ok=True)
    allv = sorted(os.listdir(LATEX_TREE))
    if base_only:
        keep = [x for x in allv if x in BASE_ONLY]
    else:
        keep = [x for x in needed_folders() if x != leave_out and x in allv]
    for n in ('pdflatex', 'latex', 'pdftoppm', 'pdfinfo', 'dvipng',
              'kpsewhich', 'gs', 'dvipdfmx'):
        real = shutil.which(n)
        if real is None or n in drop:
            continue
        line = ''
        if n in ('pdflatex', 'latex') and (leave_out or base_only):
            line = texinputs(keep)
        tail = 'exec %s "$@"\n' % real
        if n == 'pdftoppm' and truncate:
            tail = ('%s "$@" || exit 1\ndd if=eq.png bs=100 count=1 2>/dev/null > eq.cut && '
                    'mv eq.cut eq.png\n' % real)
        wrapper(os.path.join(d, n), line + tail)
    return d


def log_server(name):
    """A datagram socket like the one the Document Manager makes.  The name
    is relative to the folder of the test, because its path is too long for
    a socket: the Editor is started in that folder."""
    os.chdir(tmp)
    s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    s.bind(name)
    s.setblocking(False)
    return s


class Pic:
    """The pixels of an xwd picture of any depth."""

    def __init__(self, raw):
        h = struct.unpack('>25I', raw[:100])
        self.w, self.h = h[4], h[5]
        self.bpp = h[11] // 8
        self.bpl = h[12]
        self.order = 'little' if h[7] == 0 else 'big'
        self.masks = (h[14], h[15], h[16])
        self.off = h[0] + h[19] * 12
        self.raw = raw

    def px(self, x, y):
        i = self.off + y * self.bpl + x * self.bpp
        return int.from_bytes(self.raw[i:i + self.bpp], self.order)

    def bands(self, y0, y1):
        """The number of pixels of the red, green and blue bands in the rows
        y0 to y1, and the left edge of each (None for a band not seen)."""
        cnt = [0, 0, 0]
        left = [None, None, None]
        sh = [(m & -m).bit_length() - 1 for m in self.masks]
        mx = [m >> s for m, s in zip(self.masks, sh)]
        for y in range(max(y0, 0), min(y1, self.h)):
            for x in range(self.w):
                v = self.px(x, y)
                r, g, b = [((v & m) >> s) * 255 // mm for m, s, mm in
                           zip(self.masks, sh, mx)]
                k = None
                if r > 200 and g < 60 and b < 60:
                    k = 0
                elif g > 200 and r < 60 and b < 60:
                    k = 1
                elif b > 200 and r < 60 and g < 60:
                    k = 2
                if k is not None:
                    cnt[k] += 1
                    if left[k] is None or x < left[k]:
                        left[k] = x
        return cnt, left


def bands_right(cnt, left):
    """Three bands of about the same size, red, green, blue from the left."""
    return (all(c > 200 for c in cnt) and None not in left and
            left[0] < left[1] < left[2] and max(cnt) < 1.3 * min(cnt))


class Run:
    """The Editor in a window of a display, on the document."""

    def __init__(self, name, disp, dirs, cache, sock=None):
        self.dir = os.path.join(tmp, name)
        os.makedirs(self.dir, exist_ok=True)
        self.dump = os.path.join(self.dir, 'dump')
        self.path = os.path.join(self.dir, 't.doc')
        with open(self.path, 'wb') as f:
            f.write(document())
        bands_png(os.path.join(self.dir, 'picture.png'))
        self.cache = cache
        self.sock = sock
        self.log = []
        self.env = dict(os.environ, DISPLAY=disp, STRATA_X11_DUMP=self.dump,
            STRATA_X11_SIZE='16', STRATA_HOME=os.path.join(self.dir, 'home'),
            XDG_CONFIG_HOME=os.path.join(self.dir, 'cfg'),
            XDG_CACHE_HOME=cache, SHELL='/bin/true',
            STRATA_PROGRAM_DIRS=dirs, STRATA_LOG_SOCKET='log-' + name,
            STRATA_PREREQS=os.path.join(os.path.dirname(here), 'scripts',
                                        'prereqs.list'))
        self.logname = 'log-' + name
        self.logsock = log_server(self.logname)
        self.proc = subprocess.Popen([os.path.join(bindir, 'stred'),
            self.path], env=self.env, cwd=tmp, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        procs.append(self.proc)
        self.win = None
        for _ in range(100):
            w = subprocess.run(['xdotool', 'search', '--name', '^stred$'],
                env=self.env, capture_output=True, text=True,
                timeout=120).stdout.split()
            if w:
                self.win = w[-1]
                break
            time.sleep(0.1)

    def screen(self):
        try:
            with open(self.dump, encoding='utf-8') as f:
                return f.read()
        except OSError:
            return ''

    def rows(self):
        return self.screen().split('\x01')[0].split('\n')

    def grid(self):
        m = re.search(r'grid (\d+) (\d+) (\d+) (\d+)', self.screen())
        return tuple(int(v) for v in m.groups()) if m else None

    def lines(self):
        """The log lines that came so far."""
        while True:
            try:
                self.log.append(self.logsock.recv(4096).decode('utf-8',
                                                               'replace'))
            except BlockingIOError:
                return self.log

    def tags(self):
        """For each tag of the text: the first row and whether that row
        holds image cells."""
        out = {}
        for y, r in enumerate(self.rows()):
            m = re.match(r'(0\d) ', r)
            if m:
                out[m.group(1)] = (y, IMAGE_CELL in r)
        return out

    def settled(self):
        """The event that every picture job has ended: all five lines are
        on the screen and the dump says that no job is running or waiting."""
        s = self.screen()
        return len(self.tags()) == 5 and re.search(r' busy 0\n', s)

    def settle(self, limit=240):
        return xrest.until(self.settled, limit)

    def key(self, name):
        subprocess.run(['xdotool', 'key', '--window', self.win, name],
            env=self.env, capture_output=True, timeout=120)

    def shot(self):
        return Pic(subprocess.run(['xwd', '-silent', '-id', self.win],
            env=self.env, capture_output=True, timeout=120).stdout)

    def stop(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=60)
        self.lines()
        self.logsock.close()


def cached(cache):
    d = os.path.join(cache, 'strata', 'eqn')
    return sorted(os.listdir(d)) if os.path.isdir(d) else []


def notices(run, word):
    """The log lines about a missing item that name word."""
    return [l for l in run.lines() if 'is missing' in l and word in l]


def look(run):
    """The kinds of the five lines, 'P' for a picture and 'T' for text."""
    t = run.tags()
    return ''.join('P' if t.get('0%d' % i, (0, False))[1] else 'T'
                   for i in range(1, 6))


def picture_line_bands(run, pic):
    cw, chh = run.grid()[2], run.grid()[3]
    y0 = run.tags()['05'][0]
    return pic.bands(y0 * chh, (y0 + 8) * chh)


try:
    disp = start_xvfb(24)
    if disp is None:
        print('FAIL: Xvfb did not start')
        sys.exit(1)
    everything = folder('all')

    # ---- The control: every program is there --------------------------------
    cache = os.path.join(tmp, 'cache-control')
    r = Run('control', disp, everything, cache)
    ok = r.settle()
    check('control: every line is a picture', ok and look(r) == 'PPPPP',
          (look(r), r.screen()))
    cnt, left = picture_line_bands(r, r.shot())
    check('control: the picture has its three bands in order %s %s' %
          (cnt, left), bands_right(cnt, left))
    check('control: no message about a missing item',
          not [l for l in r.lines() if 'is missing' in l], r.lines())
    r.stop()

    # ---- An install without the extras: the decisive case -------------------
    base_only = folder('baseonly', base_only=True)
    cache = os.path.join(tmp, 'cache-extras')
    r = Run('extras', disp, base_only, cache)
    ok = r.settle()
    check('no extras: every line is drawn as text', ok and look(r) == 'TTTTT',
          (look(r), r.screen()))
    cls = notices(r, 'extarticle.cls')
    sta = notices(r, 'standalone.cls')
    check('no extras: extarticle.cls is named once, with its package and '
          'what is lost', len(cls) == 1 and 'texlive-latex-extra' in cls[0]
          and 'lost:' in cls[0] and 'LaTeX markers' in cls[0], r.lines())
    check('no extras: standalone.cls is named once, with its package',
          len(sta) == 1 and 'texlive-latex-extra' in sta[0], r.lines())
    check('no extras: the message is once for each item, not for each '
          'marker (two markers, a key cap, an equation and a picture ask)',
          len([l for l in r.lines() if 'is missing' in l]) == 2, r.lines())
    check('no extras: the message line has the first message',
          'is missing' in r.screen(), r.screen())
    for _ in range(3):
        r.key('Right')
    ok = xrest.until(lambda: "LaTeX reported: LaTeX Error: File "
                     "`extarticle.cls'" in r.screen(), 30)
    check('no extras: the marker shows the TeX error when the cursor is on '
          'it', ok, r.screen())
    per = [l for l in r.lines() if 'block 1, line 1' in l and
           "File `extarticle.cls' not found." in l]
    check('no extras: the log has the first line of the TeX error with the '
          'place of the marker', len(per) == 1, r.lines())
    files = cached(cache)
    check('no extras: nothing that a missing file caused is kept in the '
          'cache (%s)' % files, not [f for f in files
          if f.endswith('.miss') or f.endswith('.err')], files)
    r.stop()

    # ---- The same cache, the extras are there again -------------------------
    r = Run('again', disp, everything, cache)
    ok = r.settle()
    check('recovery: with the files there the same cache gives pictures, '
          'nothing was cleared', ok and look(r) == 'PPPPP', (look(r),
          r.screen()))
    cnt, left = picture_line_bands(r, r.shot())
    check('recovery: the picture is right %s %s' % (cnt, left),
          bands_right(cnt, left))
    r.stop()

    # ---- Only standalone.cls is missing ------------------------------------
    r = Run('nostand', disp, folder('nostand', leave_out='standalone'),
            os.path.join(tmp, 'cache-nostand'))
    ok = r.settle()
    check('no standalone.cls: the markers are pictures, the equation, key '
          'cap and picture are text', ok and look(r) == 'PPTTT', (look(r),
          r.lines(), r.screen()))
    n = notices(r, 'standalone.cls')
    check('no standalone.cls: named once with texlive-latex-extra',
          len(n) == 1 and 'texlive-latex-extra' in n[0] and
          'equations and LaTeX markers as images' in n[0], r.lines())
    r.stop()

    # ---- A program is missing ----------------------------------------------
    for prog, pkg, want in (
            ('pdflatex', 'texlive-latex-base', 'TTTPT'),
            ('pdftoppm', 'poppler-utils', 'TTTPT'),
            ('latex', 'texlive-latex-base', 'PPPTP')):
        r = Run('no' + prog, disp, folder('no' + prog, drop=(prog,)),
                os.path.join(tmp, 'cache-' + prog))
        ok = r.settle()
        check('no %s: the lines are %s (P picture, T text)' % (prog, want),
              ok and look(r) == want, (look(r), r.screen()))
        n = notices(r, prog)
        check('no %s: named once with %s (the program is asked for by %d '
              'markers)' % (prog, pkg, 3 if prog != 'latex' else 1),
              len(n) == 1 and pkg in n[0] and 'lost:' in n[0], r.lines())
        check('no %s: the message line names it' % prog,
              prog in r.screen().split('\x01')[0].split('\n')[-1] or
              'is missing' in r.screen(), r.screen())
        files = cached(os.path.join(tmp, 'cache-' + prog))
        check('no %s: no failure is kept in the cache' % prog,
              not [f for f in files if f.endswith('.err') or
                   f.endswith('.miss')], files)
        r.stop()

    # ---- pdfinfo is missing: the pictures are made, the item is named -------
    r = Run('nopdfinfo', disp, folder('nopdfinfo', drop=('pdfinfo',)),
            os.path.join(tmp, 'cache-pdfinfo'))
    ok = r.settle()
    n = notices(r, 'pdfinfo')
    check('no pdfinfo: the pictures are made and the item is named once',
          ok and look(r) == 'PPPPP' and len(n) == 1 and 'poppler-utils' in
          n[0], (look(r), r.lines()))
    r.stop()

    # ---- A picture that is not whole is not put on the display -------------
    cache = os.path.join(tmp, 'cache-cut')
    r = Run('cut', disp, folder('cut', truncate=True), cache)
    ok = r.settle()
    pngs = [f for f in cached(cache) if f.endswith('.png')]
    sizes = [os.path.getsize(os.path.join(cache, 'strata', 'eqn', f))
             for f in pngs]
    check('a picture file that was cut short is drawn as text and not kept '
          'in the cache (only the equation, which dvipng made, is there)',
          ok and look(r) == 'TTTPT' and len(pngs) == 1 and
          all(n > 100 for n in sizes), (look(r), cached(cache), sizes))
    r.stop()

    # ---- Displays of other depths -------------------------------------------
    for depth in (16, 30):
        d2 = start_xvfb(depth)
        if d2 is None:
            print('note: this Xvfb has no depth %d' % depth)
            continue
        r = Run('depth%d' % depth, d2, everything,
                os.path.join(tmp, 'cache-depth%d' % depth))
        ok = r.settle()
        pic = r.shot()
        check('depth %d: every line is a picture' % depth,
              ok and look(r) == 'PPPPP', (look(r), r.screen()))
        cnt, left = picture_line_bands(r, pic)
        check('depth %d: the pixels of the picture are right %s %s' %
              (depth, cnt, left), bands_right(cnt, left))
        r.stop()

    # ---- A display without a TrueColor visual -------------------------------
    d8 = start_xvfb(8)
    if d8 is None:
        print('note: this Xvfb has no depth 8')
    else:
        r = Run('depth8', d8, everything, os.path.join(tmp, 'cache-depth8'))
        ok = xrest.until(lambda: len(r.tags()) == 5, 60)
        n = [l for l in r.lines() if 'TrueColor' in l and
             'cannot be drawn' not in l]
        check('depth 8: no picture is drawn and the log says why',
              ok and look(r) == 'TTTTT' and len(n) == 1, (look(r), r.lines()))
        r.stop()
finally:
    for p in procs:
        if p.poll() is None:
            p.terminate()
    for p in xvfbs:
        p.terminate()
    shutil.rmtree(tmp, ignore_errors=True)

print('xtexmissing: %d failures' % fails)
sys.exit(1 if fails else 0)
