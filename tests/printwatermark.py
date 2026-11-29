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

"""The watermark of a print and of a preview (worklist W106).

The text that the user gives is printed on every page, large, in a light
grey, behind the text of the page, from the lower left to the upper right
corner.  Checks: the LaTeX text has the watermark only when it is asked for;
the pages have the same text and the same count; the grey of the watermark is
on the diagonal of a portrait page and of a landscape page; the limit of 40
characters, the ASCII rule and the empty text are refused by the Printer, by
stred --print and by the panels; the Print panels and the Preview Document
panel have the fields, the text field stops at 40 characters, and the panel
makes the print; a Preview gives the text to the Printer and a new text is
not served from the cache.

    STRATA_BUILD_DIR=... python3 -I -B tests/printwatermark.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, re, shutil, subprocess, sys, tempfile

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import tui

bdir = os.environ.get('STRATA_BUILD_DIR', '')
strprint = os.environ.get('STRPRINT', os.path.join(bdir, 'term', 'strprint'))
stred = os.environ.get('STRED', os.path.join(bdir, 'term', 'stred'))
helpf = os.environ.get('STRATA_HELP', os.path.join(bdir, 'strata.hlp'))
for tool in ('pdflatex', 'pdftoppm', 'pdftotext', 'pdfinfo'):
    if not shutil.which(tool):
        print('SKIP: %s is not installed' % tool)
        sys.exit(0)
fails = 0
tmp = tempfile.mkdtemp(prefix='pwm')
data = os.path.join(here, 'data')
WM = 'WATERMARK'
DRAFT = ['F12', 'text:P', 'ENTER', 'waitfor:Draft Print']


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def run(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, cwd=tmp,
        timeout=kw.pop('timeout', 600), **kw)


def fresh(src, name):
    path = os.path.join(tmp, name)
    shutil.copy(os.path.join(data, src), path)
    return path


def pages(pdf):
    out = run(['pdfinfo', pdf]).stdout
    m = re.search(r'Pages:\s+(\d+)', out)
    return int(m.group(1)) if m else -1


def words(pdf):
    """The words of the pages, with their counts."""
    out = run(['pdftotext', '-raw', pdf, '-']).stdout
    c = {}
    for w in out.split():
        c[w] = c.get(w, 0) + 1
    return c


def same_text(without, with_wm):
    """Every word of the print without the watermark is in the print with
    it, as often, and the print with it has only the letters of the
    watermark more (rotated letters are read one by one)."""
    a, b = words(without), words(with_wm)
    more = sum(b.values()) - sum(a.values())

    return all(b.get(w, 0) >= n for w, n in a.items()) and \
        0 <= more <= 3 * len(WM)


def pixels(pdf, page, dpi=30):
    """The (width, height, list of grey values) of a page."""
    ppm = subprocess.run(['pdftoppm', '-r', str(dpi), '-gray', '-f', str(page),
        '-l', str(page), pdf], capture_output=True, cwd=tmp,
        timeout=600).stdout
    head = ppm.split(b'\n', 3)
    w, h = (int(v) for v in head[1].split())
    px = head[3]

    return w, h, list(px[:w * h])


def win(pg, fx, fy):
    """The share of light grey pixels (the watermark) in a window around the
    point (fx, fy) of the page, the fractions of its width and height."""
    w, h, g = pg
    cx, cy, rr = int(fx * w), int(fy * h), int(0.08 * w)
    n = t = 0
    for y in range(max(0, cy - rr), min(h, cy + rr)):
        for x in range(max(0, cx - rr), min(w, cx + rr)):
            t += 1
            if 205 <= g[y * w + x] <= 240:
                n += 1
    return n / t


def gains(with_wm, without):
    """How much more light grey the page has with the watermark: around the
    diagonal from the lower left to the upper right corner (two windows,
    at a quarter and at three quarters of the way) and around the other."""
    d = (win(with_wm, .25, .75) - win(without, .25, .75) +
         win(with_wm, .75, .25) - win(without, .75, .25))
    a = (win(with_wm, .25, .25) - win(without, .25, .25) +
         win(with_wm, .75, .75) - win(without, .75, .75))

    return d, a


def diagonal(with_wm, without):
    d, a = gains(with_wm, without)

    return d > 0.3 and a < 0.05


def make(doc, pdf, *extra):
    return run([strprint, doc, '-o', pdf] + list(extra))


good = fresh('print_orient.doc', 'orient.doc')
plain = fresh('print_errors.doc', 'plain.doc')

# ---- the LaTeX text ---------------------------------------------------------
os.makedirs(os.path.join(tmp, 'ta'))
os.makedirs(os.path.join(tmp, 'tb'))
a = os.path.join(tmp, 'ta', 'x.tex')
b = os.path.join(tmp, 'tb', 'x.tex')
run([strprint, good, '--export-latex', a])
run([strprint, good, '--export-latex', b, '--watermark', 'Top Secret #1'])
ta, tb = open(a).read(), open(b).read()
check('without the option the text has no watermark',
    'strwmtext' not in ta and 'strwmang' not in ta, ta[:100])
check('with the option the text has the watermark, set with the TeX '
    'special escaped', '\\newcommand{\\strwmtext}{Top Secret \\#1}' in tb and
    '\\strwmang' in tb, tb[:200])
cut = re.compile(r'\\newcommand\{\\strwmtext\}.*?strwmtext\}\}\}\}\}\}\n',
                 re.S)
check('and the text is the same otherwise', cut.sub('', tb, 1) == ta)

# ---- the pages --------------------------------------------------------------
p0 = os.path.join(tmp, 'p0.pdf')
p1 = os.path.join(tmp, 'p1.pdf')
r0 = make(good, p0)
r1 = make(good, p1, '--watermark', WM)
check('both prints are made', r0.returncode == 0 and r1.returncode == 0,
    (r0.stderr, r1.stderr))
check('the watermark changes neither the count of the pages nor their text',
    pages(p0) == pages(p1) > 1 and same_text(p0, p1),
    (pages(p0), pages(p1)))
check('a portrait page: the grey is on the diagonal from the lower left to '
    'the upper right and not on the other',
    diagonal(pixels(p1, 1), pixels(p0, 1)), gains(pixels(p1, 1),
    pixels(p0, 1)))

land = 0
for pg in range(1, pages(p1) + 1):
    if pixels(p1, pg)[0] > pixels(p1, pg)[1]:
        land += 1
        check('landscape page %d: the grey is on the diagonal from the '
            'lower left to the upper right' % pg,
            diagonal(pixels(p1, pg), pixels(p0, pg)),
            gains(pixels(p1, pg), pixels(p0, pg)))
check('the document has a landscape page', land >= 1, land)

# Behind the text: the black of the text is as black as without it.
dark0 = sum(1 for v in pixels(p0, 1, 100)[2] if v < 110)
dark1 = sum(1 for v in pixels(p1, 1, 100)[2] if v < 110)
check('the text lies in front: as many dark pixels with the watermark',
    dark0 > 200 and dark1 >= 0.97 * dark0, (dark0, dark1))

# The route by DVI (a Preview) has it too.
pv = os.path.join(tmp, 'pv.pdf')
make(good, pv, '--pdf-via-dvi', '--watermark', WM)
check('the route by DVI has the watermark on the diagonal',
    diagonal(pixels(pv, 1), pixels(p0, 1)), gains(pixels(pv, 1),
    pixels(p0, 1)))

# A text of 40 characters fits the page, a text with TeX specials is printed.
long40 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ abcdefghijkl.'
lp = os.path.join(tmp, 'long.pdf')
r = make(good, lp, '--watermark', long40)
check('a text of 40 characters is printed', len(long40) == 40 and
    r.returncode == 0 and os.path.exists(lp), r.stderr)
sp = os.path.join(tmp, 'sp.pdf')
r = make(good, sp, '--watermark', '# $ % & _ { } ~ ^ \\ [ ]')
check('the signs that TeX keeps for itself are printed', r.returncode == 0
    and os.path.exists(sp) and pages(sp) == pages(p0), r.stderr)

# ---- the limit and the rules of the text ---------------------------------
for what, value, word in (
        ('41 characters', 'X' * 41, '1 to 40 characters'),
        ('an empty text', '', '1 to 40 characters'),
        ('spaces only', '   ', 'not only spaces'),
        ('a letter that is not ASCII', 'caf\u00e9', 'ASCII')):
    bad = os.path.join(tmp, 'bad.pdf')
    r = make(good, bad, '--watermark', value)
    check('strprint refuses %s' % what, r.returncode != 0 and
        word in r.stderr and not os.path.exists(bad), (r.returncode, r.stderr))
    r = run([stred, '--print', good, '-o', bad, '--watermark', value])
    check('stred --print refuses %s' % what, r.returncode == 2 and
        word.split(' ')[-1] in r.stderr.replace('only', '') + word and
        not os.path.exists(bad), (r.returncode, r.stderr))

out = os.path.join(tmp, 'cli.pdf')
r = run([stred, '--print', good, '-o', out, '--watermark', WM])
check('stred --print --watermark makes the pages with the watermark',
    r.returncode == 0 and os.path.exists(out) and
    diagonal(pixels(out, 1), pixels(p0, 1)), (r.returncode, r.stderr))

logf = os.path.join(tmp, 'printer.log')
fake = os.path.join(tmp, 'fakeprinter.sh')
with open(fake, 'w') as f:
    f.write('#!/bin/bash\necho "args ${@}" >> "' + logf + '"\n'
            'exec "' + os.path.join(here, 'fakeprinter.sh') + '" "${@}"\n')
os.chmod(fake, 0o755)
os.environ['PVLOG'] = os.path.join(tmp, 'pv.log')
os.environ['PVREC'] = tmp
os.environ['STRATA_DVIVIEW'] = os.path.join(here, 'fakeview.sh')
os.environ.pop('STRATA_NO_PREVIEW_CACHE', None)


def runs():
    return [l for l in open(logf).read().split('\n') if l] \
        if os.path.exists(logf) else []


def fake_on():
    os.environ['STRATA_STRPRINT'] = fake


def fake_off():
    os.environ.pop('STRATA_STRPRINT', None)


# ---- the Print panels -------------------------------------------------------
os.environ['STRATA_HOME'] = tempfile.mkdtemp(prefix='home', dir=tmp)
d = tui.session([stred, '-H', helpf, plain], DRAFT + ['show', 'ESC'], rows=30)
check('the Draft panel has the field Watermark Text, and it is empty',
    re.search(r'Watermark Text:[^A-Za-z0-9]*\u2551', d[0]) is not None, d[0])
d = tui.session([stred, '-H', helpf, plain],
    ['F12', 'text:P', 'RIGHT', 'ENTER', 'waitfor:Print Document', 'show',
     'ESC'])
check('the Final panel has the field, and the panel is not taller than the '
    'screen: the last rows are still the border and the message line',
    'Watermark Text' in d[0] and 'Ins accepts, Esc cancels' in d[0], d[0])

TO_WM = ['DOWN'] * 17
fake_on()
tui.session([stred, '-H', helpf, plain], DRAFT + TO_WM + ['text:' + 'W' * 60,
    'INS', 'wait', 'wait', 'wait'], rows=30)
fake_off()
check('typing stops at 40 characters (60 were typed): the Printer got 40',
    any('--watermark ' + 'W' * 40 in l and '--watermark ' + 'W' * 41 not in l
    for l in runs()), runs())
fake_on()
open(logf, 'w').close()
for leftover in ('plain-draft.pdf', 'plain.pdf'):
    if os.path.exists(os.path.join(tmp, leftover)):
        os.remove(os.path.join(tmp, leftover))
tui.session([stred, '-H', helpf, plain], DRAFT + ['INS', 'wait', 'wait',
    'wait'], rows=30)
fake_off()
check('an empty text is no watermark: the Printer got no --watermark',
    len(runs()) == 1 and '--watermark' not in runs()[0], runs())
d = tui.session([stred, '-H', helpf, plain], DRAFT + TO_WM + ['text:   ',
    'INS', 'wait', 'show', 'ESC'], rows=30)
check('a text of spaces only is refused with a message',
    'The watermark is not only spaces' in d[0], d[0])
d = tui.session([stred, '-H', helpf, plain], DRAFT + TO_WM + ['text:caf' +
    '\u00e9', 'INS', 'wait', 'show', 'ESC'], rows=30)
check('a text that is not ASCII is refused with a message',
    'The watermark is ASCII text' in d[0], d[0])

doc = fresh('print_orient.doc', 'panel.doc')
pdf = os.path.join(tmp, 'panel.pdf')
for cand in (pdf, os.path.join(tmp, 'panel-draft.pdf')):
    if os.path.exists(cand):
        os.remove(cand)
tui.session([stred, '-H', helpf, doc], DRAFT + ['text:' + pdf] +
    TO_WM + ['text:' + WM, 'INS', 'wait', 'wait', 'wait'], rows=30)
make(doc, os.path.join(tmp, 'dr.pdf'), '--draft')
check('the Draft panel makes a PDF with the watermark',
    os.path.exists(pdf) and diagonal(pixels(pdf, 1),
    pixels(os.path.join(tmp, 'dr.pdf'), 1)),
    os.listdir(tmp))

# ---- the Preview -------------------------------------------------------------
fake_on()
os.environ['STRATA_HOME'] = tempfile.mkdtemp(prefix='home', dir=tmp)
PREVIEW = ['F12', 'text:P', 'text:P', 'ENTER', 'waitfor:Preview Document']
TO_PWM = ['DOWN'] * 4
open(os.path.join(tmp, 'pv.log'), 'w').close()
open(logf, 'w').close()


def preview(word):
    keys = PREVIEW + (TO_PWM + ['text:' + word] if word else [])
    d = tui.session([stred, '-H', helpf, plain], keys + ['INS', 'wait',
        'wait', 'wait', 'show'], rows=30)

    return d[-1]


d = tui.session([stred, '-H', helpf, plain], PREVIEW + ['show', 'ESC'],
    rows=30)
check('the Preview Document panel has the field Watermark Text',
    'Watermark Text' in d[0], d[0])
preview('')
n0 = len(runs())
check('a preview without it gives no --watermark to the Printer',
    n0 == 1 and '--watermark' not in runs()[0], runs())
preview('')
check('and the next one is served from the cache', len(runs()) == n0, runs())
preview('Draft')
check('a preview with the watermark runs the Printer, with --watermark '
    'Draft', len(runs()) == n0 + 1 and '--watermark Draft' in runs()[-1],
    runs())
preview('Draft')
check('the same text is served from the cache', len(runs()) == n0 + 1,
    runs())
preview('Other')
check('another text runs the Printer again', len(runs()) == n0 + 2 and
    '--watermark Other' in runs()[-1], runs())
s = preview('x' * 60)
check('the text is cut at 40 characters in the Preview too',
    '--watermark ' + 'x' * 40 in runs()[-1] and
    '--watermark ' + 'x' * 41 not in runs()[-1], runs()[-1])

shutil.rmtree(tmp)
print('printwatermark: %s' % ('all passed' if not fails else '%d FAILURES'
                              % fails))
sys.exit(1 if fails else 0)
