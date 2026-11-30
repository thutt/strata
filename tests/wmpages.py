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

"""The watermark is on every page of a long print (worklist W139).

The owner printed the Writing Tools Tutorial with the watermark Draft and
found no watermark on the first two pages.  The PDF of the Printer has the
same watermark block at the start of the content stream of every page of
that document, for the Final and the Draft print, for the route by DVI and
for a print that failed, and the pages that hold no picture show the grey of
the watermark when they are rendered.  This test pins that for a document
with a title page, pictures, a table of contents and an Error Log page, so
that a page without the watermark is found.

The checks use the real document manual/doc/WritingToolsTutorial.doc.  A
mutation check puts the first two pages of a print without a watermark in
front of the other pages of a print with one: the check must find pages 1 and
2.  Another print has no watermark at all: the check must find every page.

    STRATA_BUILD_DIR=... python3 -I -B tests/wmpages.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, re, shutil, subprocess, sys, tempfile, zlib

here = os.path.dirname(os.path.abspath(__file__))
bdir = os.environ.get('STRATA_BUILD_DIR', '')
strprint = os.environ.get('STRPRINT', os.path.join(bdir, 'term', 'strprint'))
docdir = os.path.join(here, '..', 'manual', 'doc')
doc = os.path.join(docdir, 'WritingToolsTutorial.doc')
LIMIT = 600
PERCENT = 35
for tool in ('pdflatex', 'pdftoppm', 'pdfinfo', 'pdfseparate', 'pdfunite',
             'pdfimages'):
    if not shutil.which(tool):
        print('SKIP: %s is not installed' % tool)
        sys.exit(0)
if not os.path.exists(strprint) or not os.path.exists(doc):
    print('SKIP: build the programs first (strprint) and make the documents')
    sys.exit(0)
fails = 0
tmp = tempfile.mkdtemp(prefix='wmp')


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def run(args, cwd=None):
    return subprocess.run(args, capture_output=True, text=True, cwd=cwd,
                          timeout=LIMIT)


def make(src, pdf, *extra, wm=True, docroot=docdir):
    """Print src to pdf, with the watermark Draft unless wm is false."""
    args = [strprint, src, '-o', pdf, '--docdir', docroot]
    if wm:
        args += ['--watermark', 'Draft', '--watermark-darkness',
                 str(PERCENT)]
    return run(args + list(extra), cwd=os.path.dirname(src))


def pages(pdf):
    out = run(['pdfinfo', pdf]).stdout
    m = re.search(r'Pages:\s+(\d+)', out)

    return int(m.group(1)) if m is not None else 0


def streams(pdf):
    """The decoded content streams of the pages (pdfTeX writes one plain
    flate stream for each page)."""
    raw = open(pdf, 'rb').read()
    out = []
    for m in re.finditer(rb'stream\r?\n', raw):
        end = raw.find(b'endstream', m.end())
        try:
            out.append(zlib.decompress(raw[m.end():end]).decode('latin1'))
        except zlib.error:
            pass

    return [t for t in out if re.search(r'\bTf\b', t) and ' Td' in t]


def head(stream):
    """The watermark block of a content stream: from its start to the Q Q
    that closes the rotation and the scale, or None for a page without one."""
    end = stream.find('Q\nQ')
    if end < 0 or not stream.startswith('1 0 0 1 '):
        return None

    return stream[:end + 3]


def grey_text(percent):
    return '%s g' % ('%.2f' % ((100 - percent) / 100)).rstrip('0').rstrip('.')


def blocks(pdf):
    """The watermark block of every page, None where a page has none."""
    return [head(s) for s in streams(pdf)]


def image_pages(pdf):
    """The numbers of the pages that hold a picture."""
    out = run(['pdfimages', '-list', pdf]).stdout.split('\n')[2:]

    return {int(l.split()[0]) for l in out if l.split()}


def pixels(pdf, page):
    ppm = subprocess.run(['pdftoppm', '-r', '30', '-gray', '-f', str(page),
        '-l', str(page), pdf], capture_output=True, timeout=LIMIT).stdout
    hd = ppm.split(b'\n', 3)
    w, h = (int(v) for v in hd[1].split())

    return w * h, hd[3][:w * h]


def without_watermark(pdf, plain, skip_pictures=True):
    """The pages of pdf whose rendering does not differ from the same print
    without the watermark (plain) by at least one percent of the pixels.  A
    page that holds a picture is not looked at: a screen shot covers the
    watermark, which is behind the page."""
    covered = image_pages(pdf) if skip_pictures else set()
    missing = []
    for pg in range(1, pages(pdf) + 1):
        if pg in covered:
            continue
        n, a = pixels(pdf, pg)
        _, b = pixels(plain, pg)
        diff = sum(1 for x, y in zip(a, b) if abs(x - y) > 8)
        if diff < 0.01 * n:
            missing.append(pg)

    return missing


def missing_blocks(pdf):
    """The pages whose content stream has no watermark block, or has one that
    differs from the block of the first page."""
    bl = blocks(pdf)
    first = next((b for b in bl if b is not None), None)

    return [i + 1 for i, b in enumerate(bl) if b is None or b != first]


# ---- the Final print and the Draft print ------------------------------------
final = os.path.join(tmp, 'final.pdf')
plain = os.path.join(tmp, 'plain.pdf')
r1 = make(doc, final)
r0 = make(doc, plain, wm=False)
n = pages(final)
check('the tutorial is printed with and without the watermark',
    r1.returncode == 0 and r0.returncode == 0 and n >= 8 and
    n == pages(plain), (r1.stderr, r0.stderr, n))
check('every page has a content stream', len(streams(final)) == n,
      (len(streams(final)), n))
bl = blocks(final)
check('the first page has the watermark block, with the grey that was set '
      'and the text',
    bl[0] is not None and grey_text(PERCENT) in bl[0] and '(Draft)' in bl[0],
    bl[0])
check('every page, the first two included, has the same watermark block',
    missing_blocks(final) == [], missing_blocks(final))
check('the pages without a picture show the watermark when rendered',
    without_watermark(final, plain) == [], without_watermark(final, plain))

draft = os.path.join(tmp, 'draft.pdf')
plain_d = os.path.join(tmp, 'plain-draft.pdf')
rd1 = make(doc, draft, '--draft')
rd0 = make(doc, plain_d, '--draft', wm=False)
check('the Draft print has the watermark on every page',
    rd1.returncode == 0 and rd0.returncode == 0 and missing_blocks(draft) == []
    and without_watermark(draft, plain_d) == [], (rd1.stderr, rd0.stderr))

# ---- the contents, the lists and the index (more pages before the text) -----
opts = ['--contents', '3', '--index', '--list-figures', '--list-pictures',
        '--list-tables']
front = os.path.join(tmp, 'front.pdf')
plain_f = os.path.join(tmp, 'plain-front.pdf')
rf1 = make(doc, front, *opts)
rf0 = make(doc, plain_f, *opts, wm=False)
check('a print with a table of contents and lists has more pages and the '
      'watermark on every one',
    rf1.returncode == 0 and rf0.returncode == 0 and pages(front) > n and
    missing_blocks(front) == [] and without_watermark(front, plain_f) == [],
    (rf1.stderr, pages(front), n))

# ---- the route by DVI (the Preview) -----------------------------------------
via = os.path.join(tmp, 'via.pdf')
plain_v = os.path.join(tmp, 'plain-via.pdf')
rv1 = make(doc, via, '--pdf-via-dvi')
rv0 = make(doc, plain_v, '--pdf-via-dvi', wm=False)
check('the route by DVI has the watermark on every page',
    rv1.returncode == 0 and rv0.returncode == 0 and pages(via) == n and
    without_watermark(via, plain_v) == [], (rv1.stderr, rv0.stderr))

# ---- a print that failed (the pictures are not found) ----------------------
nopic = os.path.join(tmp, 'nopic')
os.makedirs(nopic)
shutil.copy(doc, nopic)
bad = os.path.join(tmp, 'bad.pdf')
plain_b = os.path.join(tmp, 'plain-bad.pdf')
src = os.path.join(nopic, os.path.basename(doc))
rb1 = make(src, bad, '--draft', docroot=nopic)
rb0 = make(src, plain_b, '--draft', wm=False, docroot=nopic)
check('a print that failed, with its Error Log page, has the watermark on '
      'every page',
    rb1.returncode != 0 and pages(bad) >= 2 and pages(bad) == pages(plain_b)
    and missing_blocks(bad) == [] and without_watermark(bad, plain_b) == [],
    (rb1.returncode, pages(bad), pages(plain_b)))

# ---- the mutations: the check finds a page without the watermark ------------
sep = os.path.join(tmp, 'sep')
os.makedirs(sep)
run(['pdfseparate', final, os.path.join(sep, 'w-%02d.pdf')])
run(['pdfseparate', plain, os.path.join(sep, 'n-%02d.pdf')])
mixed = os.path.join(tmp, 'mixed.pdf')
parts = [os.path.join(sep, ('n-%02d.pdf' if pg <= 2 else 'w-%02d.pdf') % pg)
         for pg in range(1, n + 1)]
run(['pdfunite'] + parts + [mixed])
bare = [pg for pg in (1, 2) if pg not in image_pages(mixed)]
check('the check finds the first two pages when they lack the watermark',
    pages(mixed) == n and missing_blocks(mixed) == [1, 2] and
    without_watermark(mixed, plain) == bare and len(bare) >= 1,
    (missing_blocks(mixed), without_watermark(mixed, plain), bare))
check('the check finds every page of a print without the watermark',
    missing_blocks(plain) == list(range(1, n + 1)) and
    without_watermark(plain, plain, False) == list(range(1, n + 1)),
    missing_blocks(plain))

shutil.rmtree(tmp)
print('wmpages: %s' % ('all passed' if not fails else '%d FAILURES' % fails))
sys.exit(1 if fails else 0)
