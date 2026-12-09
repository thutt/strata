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

"""A missing TeX program or file is an error condition, in the terminal and
on the command line (docs/MISSING-TOOLS.txt).

The terminal Editor draws no pictures, so its markers are always text and it
shows no message about the programs of the pictures; where it differs from the
window is Print, which needs pdflatex.  The checks, with folders of stand-in
programs (STRATA_PROGRAM_DIRS, which a release build never reads) and a
pdflatex that starts the real one with a search path from which a class is
left out (the true failure of an install without the extras):

  - Print, Final without pdflatex names the program, its package and what is
    lost, with the words of the list that strata-doctor reads
    (scripts/prereqs.list: one source of the names);
  - the Printer without pdflatex says the same, and with extarticle.cls
    missing its error list names the file and the package;
  - the list is found next to the programs of a build;
  - with the file there again the same document prints (nothing is cached);
  - the terminal Editor on a document with LaTeX markers, a key cap, an
    equation and a picture draws them as text and shows no message.

    STRATA_BUILD_DIR=... python3 -I -B tests/texmissing.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
build = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(build, 'term', 'stred'))
helpf = os.environ.get('STRATA_HELP', os.path.join(build, 'strata.hlp'))
termdir = os.path.dirname(stred)
printer = os.path.join(termdir, 'strprint')
viewer = os.path.join(termdir, 'dviview')
sample = os.path.join(root, 'manual', 'samples', 'chars.doc')
LIST = os.path.join(root, 'scripts', 'prereqs.list')

for tool in ('pdflatex', 'kpsewhich'):
    if shutil.which(tool) is None:
        print('SKIP: %s is not installed' % tool)
        sys.exit(0)
if not os.path.exists(printer) or not os.path.exists(sample):
    print('SKIP: build the programs first')
    sys.exit(0)

fails = 0
tmp = tempfile.mkdtemp(prefix='tmx')
CRLF = b'\r\n'
EOL = b'\x1d'


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
          + str(extra)))
    fails += 0 if cond else 1


def listed(name):
    """The packages and the text of what is lost, from prereqs.list."""
    with open(LIST) as f:
        for line in f:
            p = line.rstrip('\n').split('|')
            if len(p) == 4 and p[1] == name and not line.startswith('#'):
                return p[2], p[3]
    return None, None


def flat(s):
    """The text inside the frame of a box on one line: what is between the
    vertical bars of each row, so that the text of the document beside the
    box is left out."""
    bar = '\u2551'
    inside = [r[r.index(bar) + 1:r.rindex(bar)] for r in s.split('\n')
              if r.count(bar) >= 2]
    return ' '.join(' '.join(inside).split())


def wrapper(path, body):
    with open(path, 'w') as f:
        f.write('#!/bin/sh\n' + body)
    os.chmod(path, 0o755)


def kpse(name):
    return subprocess.run(['kpsewhich', name], capture_output=True,
        text=True, timeout=120).stdout.strip()


def folder(name, drop=(), leave_out=None):
    """Stand-in programs: the real ones, but not those in drop, and with
    pdflatex and latex that do not find the files of the folder leave_out
    of the tree of LaTeX."""
    d = os.path.join(tmp, name)
    os.makedirs(d, mode=0o755, exist_ok=True)
    latex_tree = os.path.dirname(os.path.dirname(kpse('article.cls')))
    tex_tree = os.path.dirname(latex_tree)
    # Only the folder of Latin Modern: on FreeBSD its parent is the whole
    # tree of LaTeX.
    lm = os.path.dirname(kpse('lmodern.sty'))
    keep = [x for x in sorted(os.listdir(latex_tree)) if x != leave_out]
    path = ['.'] + [os.path.join(latex_tree, x) + '//' for x in keep] + [
        os.path.join(tex_tree, 'generic') + '//',
        os.path.join(tex_tree, 'plain') + '//', lm + '//']
    for n in ('pdflatex', 'latex', 'pdftoppm', 'pdfinfo', 'dvipng',
              'kpsewhich', 'gs', 'dvipdfmx'):
        real = shutil.which(n)
        if real is None or n in drop:
            continue
        line = ''
        if n in ('pdflatex', 'latex') and leave_out:
            line = 'TEXINPUTS=%s\nexport TEXINPUTS\n' % ':'.join(path)
        wrapper(os.path.join(d, n), line + 'exec %s "$@"\n' % real)
    for p in (printer, viewer):
        if os.path.exists(p):
            os.symlink(os.path.realpath(p), os.path.join(d,
                                                          os.path.basename(p)))
    return d


def env_for(dirs):
    h = tempfile.mkdtemp(prefix='h', dir=tmp)
    os.chmod(h, 0o700)
    return {'STRATA_PROGRAM_DIRS': dirs, 'STRATA_PREREQS': LIST,
            'STRATA_HOME': h, 'TMUX': None,
            'LANG': 'en_US.UTF-8', 'LC_ALL': None, 'STRATA_ASCII': '0',
            'DISPLAY': ':99', 'TMPDIR': tmp, 'STRATA_HELP': helpf}


def edit(dirs, steps, doc):
    return tui.session([stred, doc], ['waitfor:F1: Help'] + steps,
                       env=env_for(dirs))


def printer_run(dirs, doc, pdf):
    env = dict(os.environ, STRATA_PROGRAM_DIRS=dirs, TMPDIR=tmp,
               STRATA_PREREQS=LIST, STRATA_HOME=env_for(dirs)['STRATA_HOME'])
    r = subprocess.run([printer, doc, '-o', pdf, '--no-banner',
                        '--no-error-log'], env=env, capture_output=True,
                       text=True, errors='replace', timeout=300)
    return r.returncode, r.stdout + r.stderr


def copy_sample(name):
    doc = os.path.join(tmp, name + '.doc')
    shutil.copy(sample, doc)
    return doc


def size12(name):
    """A small document with a text size of 12 points: the Printer uses the
    class extarticle for it (and article for 11 points)."""
    doc = os.path.join(tmp, name + '.doc')
    with open(doc, 'wb') as f:
        f.write(b'*R3' + CRLF + b'MR1001' + CRLF + b'PP\\1\\\x00' + CRLF +
                b'P1C33' + CRLF + b'FHA1' + CRLF + b'FTT5' + CRLF +
                b'PS12' + CRLF + b'DP0,8500,11000' + CRLF + b'*B0' + CRLF +
                b'S' + CRLF + b'TA short text.' + EOL + b'\x00' + CRLF +
                b'*E' + CRLF)
    return doc


FINAL = ['F12', 'text:P', 'RIGHT', 'ENTER']

# ---- The list is found next to the programs of a build ----------------------
if build:
    check('prereqs.list is in the build folder (share/strata), as an '
          'installation has it', os.path.exists(os.path.join(build, 'share',
          'strata', 'prereqs.list')), build)

# ---- Print, Final without pdflatex -----------------------------------------
pkg, lost = listed('pdflatex')
none = folder('none', drop=('pdflatex', 'latex'))
pdf = os.path.join(tmp, 'none.pdf')
out = edit(none, FINAL + ['text:' + pdf, 'INS',
                          'waitfor:Print needs LaTeX', 'show', 'ESC',
                          'C-q'], copy_sample('print'))
text = flat(out[0]) if out else ''
check('Print, Final without pdflatex names the program and its package '
      '(%s)' % pkg, 'The program pdflatex is missing (package %s)' % pkg in
      text, text)
check('Print, Final without pdflatex says what is lost (%s)' % lost,
      'lost: %s' % lost in text, text)
check('Print, Final without pdflatex writes no PDF file',
      not os.path.exists(pdf))

# ---- The Printer without pdflatex -------------------------------------------
rc, said = printer_run(none, copy_sample('cli'), os.path.join(tmp, 'c.pdf'))
check('the Printer without pdflatex names the program and its package',
      rc != 0 and 'pdflatex did not run' in said and
      'The program pdflatex is missing (package %s)' % pkg in said,
      (rc, said))

# ---- The Printer with extarticle.cls missing: the error names the package ---
epkg, elost = listed('extarticle.cls')
noext = folder('noext', leave_out='extsizes')
rc, said = printer_run(noext, size12('ext'), os.path.join(tmp, 'e.pdf'))
check('the Printer without extarticle.cls: the error list names the file '
      'and the package (%s)' % epkg, rc != 0 and
      "File `extarticle.cls' not found. (package %s)" % epkg in said,
      (rc, said))
check('no PDF file is written without extarticle.cls',
      not os.path.exists(os.path.join(tmp, 'e.pdf')))

# ---- The file is there again: the same document prints ---------------------
every = folder('every')
rc, said = printer_run(every, size12('ext'), os.path.join(tmp, 'e.pdf'))
check('with the file there again the same document prints',
      rc in (0, 4) and os.path.exists(os.path.join(tmp, 'e.pdf')),
      (rc, said))

# ---- The terminal Editor draws markers as text and says nothing -------------
HEADER = (b'*R3' + CRLF + b'MR1001' + CRLF + b'PP\\1\\\x00' + CRLF +
          b'P1C33' + CRLF + b'FHA1' + CRLF + b'FTT5' + CRLF +
          b'DP0,8500,11000' + CRLF + b'OKS1500' + CRLF)
body = (b'01 \x1341(S' + CRLF + b'T\\LaTeX{}\x00' + CRLF + b'\x13) end' +
        EOL + b'03 Press \x1337(1Ctrl-S\x00' + CRLF + b'\x13) end' + EOL +
        b'04 eq \x139(S' + CRLF + b'Tx^2+y^2\x00' + CRLF + b'\x13) end' +
        EOL)
mdoc = os.path.join(tmp, 'm.doc')
with open(mdoc, 'wb') as f:
    f.write(HEADER + b'*B0' + CRLF + b'S' + CRLF + b'T' + body + b'\x00' +
            CRLF + b'*E' + CRLF)
out = edit(folder('empty', drop=('pdflatex', 'latex', 'pdftoppm', 'dvipng')),
           ['wait', 'show', 'C-q'], mdoc)
screen = out[0] if out else ''
check('the terminal Editor without TeX draws the key cap and the equation '
      'as text', 'Press  Ctrl-S  end' in screen and '[EQN x^2+y^2]' in screen,
      screen)
check('the terminal Editor shows no message about missing programs',
      'is missing' not in screen, screen)

shutil.rmtree(tmp, ignore_errors=True)
print('texmissing: %s' % ('all passed' if fails == 0 else
                          '%d FAILURES' % fails))
sys.exit(1 if fails else 0)
