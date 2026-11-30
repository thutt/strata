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

"""The cache of the pages of the last preview (docs/PREVIEW-VIEWER.txt).

stred runs in a pty.  A stand-in for the Printer (tests/fakeprinter.sh) logs
its runs and makes a small DVI file, and a stand-in for the Viewer logs its
runs and gives the report that tests/fakeview.sh gives.  A preview of an
unchanged document must not run the Printer again, and every input of the
fingerprint must make it run again.  The real Printer is run once at the end,
through a wrapper that counts its runs.

    STRED=... STRATA_HELP=... python3 -I -B tests/pvcache.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, shutil, stat, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

here = os.path.dirname(os.path.abspath(__file__))
bdir = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(bdir, 'term', 'stred'))
strprint = os.path.join(os.path.dirname(stred), 'strprint')
helpf = os.environ.get('STRATA_HELP', os.path.join(bdir, 'strata.hlp'))
if not os.path.exists(stred):
    print('SKIP: build the programs first')
    sys.exit(0)
fails = 0
tmp = tempfile.mkdtemp(prefix='pvc')

CRLF = b'\r\n'
EOL = b'\x1d'
HEADER = (b'*R3' + CRLF + b'MR1001' + CRLF + b'PP\\1\\\x00' + CRLF +
          b'P1HB0' + CRLF + b'P1FB0' + CRLF + b'P1C33' + CRLF +
          b'FHA1' + CRLF + b'FTT5' + CRLF + b'DP0,8500,11000' + CRLF +
          b'YCL0' + CRLF + b'YIWN2' + CRLF)

DOCUMENT = ['F12', 'text:P', 'text:P', 'ENTER', 'INS']
DOCUMENT_TITLE = ['F12', 'text:P', 'text:P', 'ENTER', 'LEFT', 'INS']
DOCUMENT_NOLOG = ['F12', 'text:P', 'text:P', 'ENTER', 'DOWN', 'DOWN', 'DOWN',
                  'LEFT', 'INS']
BLOCK = ['F12', 'text:P', 'text:P', 'RIGHT', 'ENTER']
WAIT = ['idle']


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def marker(t, recs):
    return b'\x13' + str(t).encode() + b'(' + b''.join(
        r + CRLF for r in recs) + b'\x13)'


def blk(text):
    return b'T' + text + EOL + b'\x00' + CRLF


def flat(blocks, header=HEADER):
    out = header + b'*B0' + CRLF + b'S' + CRLF
    for i, b in enumerate(blocks):
        out += (b'' if i == 0 else b'B' + CRLF) + blk(b)
    return out + b'*E' + CRLF


def put(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)
    return path


def script(path, text):
    put(path, text.encode())
    os.chmod(path, 0o755)
    return path


class Ctx:
    """One run directory: a home, a log, the stand-ins and a document."""
    n = 0

    def __init__(self, data=None, printer=None, **env):
        Ctx.n += 1
        self.dir = os.path.join(tmp, 'c%d' % Ctx.n)
        os.makedirs(self.dir)
        self.home = os.path.join(self.dir, 'home')
        self.log = os.path.join(self.dir, 'log')
        self.rec = os.path.join(self.dir, 'rec')
        os.makedirs(self.rec)
        open(self.log, 'w').close()
        self.tmpdir = os.path.join(self.dir, 'tmp')
        os.makedirs(self.tmpdir)
        self.printer = script(os.path.join(self.dir, 'printer.sh'),
            open(os.path.join(here, 'fakeprinter.sh')).read()) \
            if printer is None else printer
        self.viewer = script(os.path.join(self.dir, 'viewer.sh'),
            '#!/bin/bash\necho "view ${1}" >> "${PVLOG}"\nexec %s "${@}"\n' %
            os.path.join(here, 'fakeview.sh'))
        self.env = {'TMPDIR': self.tmpdir, 'PVREC': self.rec,
            'PVLOG': self.log, 'STRATA_HOME': self.home,
            'STRATA_STRPRINT': self.printer, 'STRATA_DVIVIEW': self.viewer,
            'STRATA_NO_PREVIEW_CACHE': None, 'STRATA_PVCACHE_VERSION': None,
            'STRATA_PVCACHE_MAX_ENTRIES': None,
            'STRATA_PVCACHE_MAX_BYTES': None, 'PVPR_STATUS': None,
            'PVDVI_BYTES': None}
        self.env.update(env)
        self.doc = os.path.join(self.dir, 'doc.doc')

        if data is not None:
            put(self.doc, data)

    def lines(self):
        return open(self.log).read().split('\n')

    def runs(self):
        return [l for l in self.lines() if l.startswith('run ')]

    def views(self):
        return [l for l in self.lines() if l.startswith('view ')]

    def cache(self):
        d = os.path.join(self.home, 'preview-cache')
        return sorted(os.listdir(d)) if os.path.isdir(d) else None

    def go(self, keys=DOCUMENT, doc=None, **env):
        """Run stred on the document with the keys; returns the screen."""
        e = dict(self.env)
        e.update(env)
        old = {}

        for k, v in e.items():
            old[k] = os.environ.get(k)

            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

        try:
            d = tui.session([stred, '-H', helpf, doc or self.doc],
                            keys + WAIT + ['show'])
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

        return d[-1]


def counts(c):
    return len(c.runs()), len(c.views())


# ---- the plain case ----
c = Ctx(flat([b'Hello world.']))
s = c.go()
check('the first preview runs the Printer once and the Viewer once',
      counts(c) == (1, 1) and 'Preview done' in s, (counts(c), s))
check('the entry is made in the folder preview-cache of the settings folder',
      c.cache() is not None and len(c.cache()) == 1, c.cache())
ent = os.path.join(c.home, 'preview-cache', c.cache()[0])
check('the entry holds the DVI file and the fingerprint',
      sorted(os.listdir(ent)) == ['fingerprint', 'preview.dvi'],
      os.listdir(ent))
check('the cache folder and the entry are private (mode 700, files 600)',
      stat.S_IMODE(os.stat(os.path.dirname(ent)).st_mode) == 0o700 and
      stat.S_IMODE(os.stat(ent).st_mode) == 0o700 and
      stat.S_IMODE(os.stat(os.path.join(ent, 'preview.dvi')).st_mode) ==
      0o600, oct(os.stat(ent).st_mode))
s = c.go()
check('a second preview of the unchanged document does not run the Printer '
      'and still runs the Viewer', counts(c) == (1, 2), counts(c))
check('the message line reports that nothing changed since the last preview',
      'nothing changed since the last preview' in s, s)
# The Viewer is given a copy of the pages, in a folder that it owns (W107):
# the file is not the entry of the cache, which a later Preview may replace.
shown = c.views()[-1].split(' ', 1)[-1]
check('the Viewer was given a copy of the DVI file of the cache',
      shown.endswith('/preview.dvi') and 'preview-cache' not in shown and
      (not os.path.exists(shown) or open(shown, 'rb').read() ==
       open(os.path.join(ent, 'preview.dvi'), 'rb').read()), c.views())
s = c.go(DOCUMENT + ['idle'] + DOCUMENT)
check('two previews in one session: the second one does not run the Printer',
      counts(c) == (1, 4), counts(c))

# ---- every input of the fingerprint ----
def changed(name, mutate, keys=DOCUMENT, **env):
    """After a cached preview, mutate(c) and preview: the Printer runs."""
    c = Ctx(flat([b'Hello world.']))
    c.go()
    c.go()
    before = counts(c)
    mutate(c)
    s = c.go(keys, **env)
    check('%s: the Printer runs again' % name,
          counts(c) == (before[0] + 1, before[1] + 1), (before, counts(c)))
    s = c.go(keys, **env)
    check('%s: and the next preview is cached again' % name,
          counts(c) == (before[0] + 1, before[1] + 2), counts(c))
    return c


changed('a change of the text', lambda c: put(c.doc, flat([b'Hello there.'])))
changed('a change of a header setting',
        lambda c: put(c.doc, flat([b'Hello world.'],
                      HEADER.replace(b'MR1001', b'MR1002'))))
changed('a change of a field of the Preview panel (Preview Title Page?)',
        lambda c: None, DOCUMENT_TITLE)
changed('a change of a field of the Preview panel (Error Log?)',
        lambda c: None, DOCUMENT_NOLOG)
changed('a change of the version of the program',
        lambda c: None, DOCUMENT, STRATA_PVCACHE_VERSION='other')

# The kind of part: the block of the cursor is another part than the document.
c = Ctx(flat([b'Hello world.']))
c.go()
c.go(BLOCK)
check('the kind of part: a preview of the block runs the Printer again',
      counts(c) == (2, 2), counts(c))
c.go(BLOCK)
check('the preview of the block is cached by itself', counts(c) == (2, 3),
      counts(c))
c.go()
check('and the preview of the document after it runs the Printer again',
      counts(c) == (3, 4), counts(c))

# A picture that a marker names: a new size, a new time.
PIC = marker(25, [b'1pic.png\x00'])
pdata = flat([b'See ' + PIC + b' here.'])


def with_picture():
    c = Ctx(pdata)
    put(os.path.join(c.dir, 'pic.png'), b'first picture')
    return c


c = with_picture()
c.go()
c.go()
n0 = counts(c)
put(os.path.join(c.dir, 'pic.png'), b'a picture of another size')
c.go()
check('a picture file with a new size: the Printer runs again',
      counts(c)[0] == n0[0] + 1, counts(c))
c.go()
n1 = counts(c)
st = os.stat(os.path.join(c.dir, 'pic.png'))
os.utime(os.path.join(c.dir, 'pic.png'), (st.st_atime, st.st_mtime + 7))
c.go()
check('a picture file with a new time of change: the Printer runs again',
      counts(c)[0] == n1[0] + 1, counts(c))
c.go()
check('an unchanged picture file: the Printer does not run again',
      counts(c)[0] == n1[0] + 1, counts(c))
os.remove(os.path.join(c.dir, 'pic.png'))
c.go()
check('a picture file that is gone: the Printer runs again',
      counts(c)[0] == n1[0] + 2, counts(c))

# An included document.
INC = marker(16, [b'1part.doc\x00'])
c = Ctx(flat([INC]))
put(os.path.join(c.dir, 'part.doc'), flat([b'The first part.']))
c.go()
c.go()
n0 = counts(c)
check('an included document: the second preview is cached', n0 == (1, 2), n0)
put(os.path.join(c.dir, 'part.doc'), flat([b'The second part.']))
c.go()
check('an included document that changed: the Printer runs again',
      counts(c)[0] == 2, counts(c))
put(os.path.join(c.dir, 'part.doc'), flat([INC.replace(b'part.doc',
                                                        b'sub.doc')]))
put(os.path.join(c.dir, 'sub.doc'), flat([b'Deep.']))
c.go()
c.go()
n2 = counts(c)
put(os.path.join(c.dir, 'sub.doc'), flat([b'Deeper.']))
c.go()
check('a part that is included by a part, changed: the Printer runs again',
      counts(c)[0] == n2[0] + 1, counts(c))

# ---- a damaged or incomplete entry ----
c = Ctx(flat([b'Hello world.']))
c.go()
ent = os.path.join(c.home, 'preview-cache', c.cache()[0])
os.remove(os.path.join(ent, 'preview.dvi'))
c.go()
check('the DVI file of the entry is missing: the Printer runs again and the '
      'entry is made again', counts(c)[0] == 2 and
      os.path.exists(os.path.join(ent, 'preview.dvi')), counts(c))
c.go()
check('the entry that was made again is used', counts(c) == (2, 3),
      counts(c))
fpf = os.path.join(ent, 'fingerprint')
data = open(fpf, 'rb').read()
open(fpf, 'wb').write(data[:len(data) // 2])
c.go()
check('a fingerprint file that is cut short: the Printer runs again',
      counts(c)[0] == 3, counts(c))
check('the entry with the cut fingerprint was replaced',
      open(fpf, 'rb').read() == data, open(fpf, 'rb').read())
c.go()
check('the replaced entry is used', counts(c)[0] == 3, counts(c))
open(os.path.join(ent, 'preview.dvi'), 'ab').write(b'x')
c.go()
check('a DVI file of another size than the entry says: the Printer runs '
      'again', counts(c)[0] == 4, counts(c))
open(fpf, 'wb').write(b'garbage\n')
c.go()
check('a fingerprint file that is no entry: the Printer runs again',
      counts(c)[0] == 5, counts(c))
c.go()
data = open(fpf, 'rb').read()
check('the entry that was made again has the line end last',
      data.endswith(b'\nend\n'), data[-30:])
open(fpf, 'wb').write(data[:-4])
c.go()
check('a fingerprint file with no line end: the Printer runs again',
      counts(c)[0] == 6, counts(c))

# ---- a run with print errors is not cached ----
c = Ctx(flat([b'Hello world.']), PVPR_STATUS='4')
s = c.go()
check('a run that ended with print errors: the pages are shown',
      counts(c) == (1, 1), counts(c))
c.go()
check('a run with print errors is not cached: the next preview runs the '
      'Printer', counts(c) == (2, 2) and not (c.cache() or []),
      (counts(c), c.cache()))
c.go(PVPR_STATUS=None)
c.go(PVPR_STATUS=None)
check('after a run with no errors the next preview is cached',
      counts(c) == (3, 4), counts(c))

# ---- the switches and the failures ----
c = Ctx(flat([b'Hello world.']), STRATA_NO_PREVIEW_CACHE='1')
c.go()
c.go()
check('STRATA_NO_PREVIEW_CACHE=1: every preview runs the Printer and no '
      'entry is made', counts(c) == (2, 2) and c.cache() is None,
      (counts(c), c.cache()))
c.go(STRATA_NO_PREVIEW_CACHE=None)
c.go(STRATA_NO_PREVIEW_CACHE=None)
check('without the variable the cache works again', counts(c) == (3, 4),
      counts(c))
c.go(STRATA_NO_PREVIEW_CACHE='1')
check('with the variable an existing entry is not read',
      counts(c) == (4, 5), counts(c))

c = Ctx(flat([b'Hello world.']))
put(os.path.join(c.home, 'preview-cache'), b'a file, not a folder')
s = c.go()
check('a cache folder that cannot be made does not make Preview fail',
      counts(c) == (1, 1) and 'Preview done' in s, (counts(c), s))
c = Ctx(flat([b'Hello world.']))
os.makedirs(c.home)
os.chmod(c.home, 0o500)
s = c.go()
check('an unwritable settings folder does not make Preview fail',
      counts(c) == (1, 1) and 'Preview done' in s, (counts(c), s))
os.chmod(c.home, 0o700)

# ---- the bounds ----
c = Ctx(None, STRATA_PVCACHE_MAX_ENTRIES='2')
docs = []
for i in range(3):
    p = put(os.path.join(c.dir, 'd%d.doc' % i), flat([b'Doc %d.' % i]))
    docs.append(p)
    c.go(doc=p)
    os.utime(os.path.join(c.home, 'preview-cache'), None)
check('at most the number of entries that is allowed are kept (2 of 3)',
      len(c.cache()) == 2, c.cache())
n = counts(c)
c.go(doc=docs[2])
c.go(doc=docs[1])
check('the newest entries were kept', counts(c)[0] == n[0], (n, counts(c)))
c.go(doc=docs[0])
check('the oldest entry was dropped first: its document runs the Printer',
      counts(c)[0] == n[0] + 1, (n, counts(c)))
c = Ctx(None, STRATA_PVCACHE_MAX_BYTES='600', PVDVI_BYTES='300')
for i in range(2):
    c.go(doc=put(os.path.join(c.dir, 'b%d.doc' % i), flat([b'Doc %d.' % i])))
check('the entries are kept while they are no larger than the bound in '
      'bytes (one of two)', len(c.cache()) == 1, c.cache())
c = Ctx(None, STRATA_PVCACHE_MAX_BYTES='100', PVDVI_BYTES='300')
c.go(doc=put(os.path.join(c.dir, 'e.doc'), flat([b'Big.'])))
check('an entry that is larger than the bound is not kept',
      not (c.cache() or []), c.cache())
c = Ctx(None)
for i in range(22):
    c.go(doc=put(os.path.join(c.dir, 'm%d.doc' % i), flat([b'Doc %d.' % i])),
         keys=DOCUMENT)
check('the bound of the program is 20 documents (22 were previewed)',
      len(c.cache()) == 20, len(c.cache()))

# ---- the real Printer ----
if shutil.which('latex') and os.path.exists(strprint):
    wrapper = '#!/bin/bash\necho "run real" >> "${PVLOG}"\nexec %s "${@}"\n' % \
        strprint
    c = Ctx(None, printer=script(os.path.join(tmp, 'wrap.sh'), wrapper))
    src = os.path.join(here, 'data', 'print_panels.doc')
    shutil.copy(src, c.doc)
    shutil.copytree(os.path.join(here, 'data', 'pics'),
                    os.path.join(c.dir, 'pics'))
    s = c.go()
    check('real programs: the first preview runs strprint and LaTeX',
          counts(c) == (1, 1), (counts(c), s))
    s = c.go()
    check('real programs: the second preview of the unchanged document does '
          'not run strprint (and so not LaTeX) and shows the pages',
          counts(c) == (1, 2) and 'nothing changed' in s, (counts(c), s))
    ents = c.cache() or []
    check('real programs: the picture file of the pages is in the entry',
          len(ents) == 1 and any(n.endswith('.png') for n in os.listdir(
              os.path.join(c.home, 'preview-cache', ents[0]))),
          ents and os.listdir(os.path.join(c.home, 'preview-cache',
                                           ents[0])))
    os.utime(os.path.join(c.dir, 'pics', 'p.png'), (1, 1))
    c.go()
    check('real programs: a picture file with another time runs strprint '
          'again', counts(c)[0] == 2, counts(c))
else:
    print('SKIP: the real Printer needs latex')

shutil.rmtree(tmp, ignore_errors=True)
print('pvcache: %d failures' % fails)
sys.exit(1 if fails else 0)
