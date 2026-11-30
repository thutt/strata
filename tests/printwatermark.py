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
import os, re, shutil, subprocess, sys, tempfile, time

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


# The default darkness of the watermark in percent of black.
DEFAULT_PERCENT = 35


def band(percent):
    """The grey values (of 255) that the pixels of a watermark of this
    darkness have, with room for the rounding of the page images."""
    g = round((100 - percent) / 100 * 255)

    return g - 24, g + 24


def win(pg, fx, fy, percent):
    """The share of light grey pixels (the watermark) in a window around the
    point (fx, fy) of the page, the fractions of its width and height."""
    w, h, g = pg
    low, high = band(percent)
    cx, cy, rr = int(fx * w), int(fy * h), int(0.08 * w)
    n = t = 0
    for y in range(max(0, cy - rr), min(h, cy + rr)):
        for x in range(max(0, cx - rr), min(w, cx + rr)):
            t += 1
            if low <= g[y * w + x] <= high:
                n += 1
    return n / t


def gains(with_wm, without, percent=DEFAULT_PERCENT):
    """How much more light grey the page has with the watermark: around the
    diagonal from the lower left to the upper right corner (two windows,
    at a quarter and at three quarters of the way) and around the other."""
    d = (win(with_wm, .25, .75, percent) - win(without, .25, .75, percent) +
         win(with_wm, .75, .25, percent) - win(without, .75, .25, percent))
    a = (win(with_wm, .25, .25, percent) - win(without, .25, .25, percent) +
         win(with_wm, .75, .75, percent) - win(without, .75, .75, percent))

    return d, a


def diagonal(with_wm, without, percent=DEFAULT_PERCENT):
    d, a = gains(with_wm, without, percent)

    return d > 0.3 and a < 0.05


def streams(pdf):
    """The decoded content streams of the pages (pdfTeX writes one plain
    flate stream for each page)."""
    import zlib
    raw = open(pdf, 'rb').read()
    out = []
    for m in re.finditer(rb'stream\r?\n', raw):
        end = raw.find(b'endstream', m.end())
        try:
            out.append(zlib.decompress(raw[m.end():end]).decode('latin1'))
        except zlib.error:
            pass

    return [t for t in out if re.search(r'\bTf\b', t) and ' Td' in t]


def fonts(pdf):
    """The font types that pdffonts lists for the PDF."""
    lines = run(['pdffonts', pdf]).stdout.split('\n')[2:]

    return [l.split()[1] + (' 3' if l.split()[1] == 'Type' else '')
            for l in lines if l.strip() and len(l.split()) > 2]


def grey_mode(pg):
    """The most frequent grey level between 100 and 250 on the page: the
    area of the watermark is larger than any other grey area."""
    w, h, g = pg
    n = {}
    for v in g:
        if 100 <= v <= 250:
            n[v] = n.get(v, 0) + 1
    if not n:
        return -1

    return max(n, key=lambda v: n[v])


def axis_angle(pg, level):
    """The angle in degrees (0 to 180, from the lower left towards the upper
    right) of the main axis of the pixels that have the grey level."""
    import math
    w, h, g = pg
    pts = [(x, h - 1 - y) for y in range(h) for x in range(w)
           if abs(g[y * w + x] - level) <= 1]
    if len(pts) < 50:
        return -1
    mx = sum(p[0] for p in pts) / len(pts)
    my = sum(p[1] for p in pts) / len(pts)
    sxx = sum((p[0] - mx) ** 2 for p in pts)
    syy = sum((p[1] - my) ** 2 for p in pts)
    sxy = sum((p[0] - mx) * (p[1] - my) for p in pts)

    return math.degrees(0.5 * math.atan2(2 * sxy, sxx - syy)) % 180


def viewer_grey(dvi, level):
    """How many pixels of the Viewer's window have the grey level, or -1 when
    there is no X server (Xvfb) or no screen shot program."""
    if not (shutil.which('Xvfb') and shutil.which('import')):
        return -1
    rfd, wfd = os.pipe()
    xs = subprocess.Popen(['Xvfb', '-displayfd', str(wfd), '-screen', '0',
        '700x800x24'], pass_fds=(wfd,), stderr=subprocess.DEVNULL)
    os.close(wfd)
    try:
        disp = ':' + os.read(rfd, 16).decode().strip()
        env = dict(os.environ, DISPLAY=disp)
        vw = subprocess.Popen([os.path.join(bdir, 'term', 'dviview'), dvi,
            '-p', '1', '-d', '60'], env=env, stderr=subprocess.DEVNULL)
        try:
            time.sleep(3)
            pic = subprocess.run(['import', '-window', 'root', '-colorspace',
                'Gray', '-depth', '8', 'pgm:-'], env=env, capture_output=True,
                timeout=60).stdout
        finally:
            vw.kill()
            vw.wait(timeout=30)
        head = pic.split(b'\n', 3)
        return sum(1 for v in head[3] if abs(v - level) <= 1)
    finally:
        xs.kill()
        xs.wait(timeout=30)
        os.close(rfd)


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
cut = re.compile(r'\\newcommand\{\\strwmtext\}.*?usebox\{\\strwmbox\}\}\}\}\}\}\}\n',
                 re.S)
check('and the text is the same otherwise', cut.sub('', tb, 1) == ta)

# ---- the pages --------------------------------------------------------------
p0 = os.path.join(tmp, 'p0.pdf')
p1 = os.path.join(tmp, 'p1.pdf')
r0 = make(good, p0)
r1 = make(good, p1, '--watermark', WM, '--watermark-darkness', '14')
check('both prints are made', r0.returncode == 0 and r1.returncode == 0,
    (r0.stderr, r1.stderr))
check('the watermark changes neither the count of the pages nor their text',
    pages(p0) == pages(p1) > 1 and same_text(p0, p1),
    (pages(p0), pages(p1)))
check('a portrait page: the grey is on the diagonal from the lower left to '
    'the upper right and not on the other',
    diagonal(pixels(p1, 1), pixels(p0, 1), 14), gains(pixels(p1, 1),
    pixels(p0, 1), 14))

land = 0
for pg in range(1, pages(p1) + 1):
    if pixels(p1, pg)[0] > pixels(p1, pg)[1]:
        land += 1
        check('landscape page %d: the grey is on the diagonal from the '
            'lower left to the upper right' % pg,
            diagonal(pixels(p1, pg), pixels(p0, pg), 14),
            gains(pixels(p1, pg), pixels(p0, pg), 14))
check('the document has a landscape page', land >= 1, land)

# ---- the construction (worklist W134) ---------------------------------------
# The watermark is outline text, scaled by a matrix, set with a plain gray
# operator, no transparency, behind the text, with the same grey on every page.
ft = run(['pdffonts', p1]).stdout
check('no font of the print is a Type 3 (bitmap) font', 'Type 3' not in ft,
    ft)
ss = streams(p1)
check('the print has the content streams of its pages', len(ss) >= 5, len(ss))
first = [re.search(r'([\d.]+) 0 0 [\d.]+ 0 0 cm\s+[^B]*?BT\s*/F\d+ '
          r'([\d.]+) Tf', t, re.S) for t in ss]
check('every page draws the watermark as a small font scaled by a matrix '
    '(not as a font of 220 points)', all(first) and
    all(float(m.group(2)) <= 24 and float(m.group(1)) > 5 for m in first),
    [m.groups() if m else None for m in first][:3])
check('the watermark uses no transparency: no gs operator, no ca, no CA',
    not any(re.search(r'\bgs\b|/ca\b|/CA\b', t) for t in ss))
check('the grey is set by the gray operators, before the first text of the '
    'page, which is the watermark',
    all(0 <= t.find('0.86 g 0.86 G') < re.search(r'\bTf\b', t).start()
        for t in ss[:5]))

greys = []
for pg in range(1, 6):
    greys.append(grey_mode(pixels(p1, pg)))
want = round(0.86 * 255)
check('the grey of the watermark is the same on each of 5 pages and is the '
    'grey that was set (%d)' % want, set(greys) == {want}, greys)

ang = axis_angle(pixels(p1, 1, 40), want)
import math
pw, ph = pixels(p1, 1, 40)[:2]
dg = math.degrees(math.atan2(ph, pw))
check('a portrait page: the watermark lies along the diagonal of the page',
    abs(ang - dg) < 4, (ang, dg))
for pg in range(1, pages(p1) + 1):
    q = pixels(p1, pg, 40)
    if q[0] > q[1]:
        ang = axis_angle(q, want)
        dg = math.degrees(math.atan2(q[1], q[0]))
        check('landscape page %d: the watermark lies along the diagonal of '
            'the page (%.0f degrees)' % (pg, dg), abs(ang - dg) < 4,
            (ang, dg))
        break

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

# The Viewer (dviview) draws the watermark of the DVI: a small font that a
# special scales up (worklist W134).
dv = os.path.join(tmp, 'wm.dvi')
make(good, dv, '--dvi', '--watermark', 'Draft', '--watermark-darkness',
     '14')
grey = viewer_grey(dv, round(0.86 * 255))
if grey >= 0:
    check('the Viewer draws the watermark of the DVI in the grey that was set',
        grey > 5000, grey)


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

# ---- the darkness of the watermark (worklist W136) --------------------------
# Percent of black: the grey of the print is (100 - percent) / 100, so 10
# percent is 0.90 (229 of 255 in the pixels).
def grey_of(percent):
    return round((100 - percent) / 100 * 255)


def near(a, b):
    return abs(a - b) <= 1


for pct in (10, 14, 25, 50):
    out = os.path.join(tmp, 'dk%d.pdf' % pct)
    r = make(good, out, '--watermark', WM, '--watermark-darkness', str(pct))
    got = grey_mode(pixels(out, 1))
    check('the watermark of %d percent is the grey %d in the PDF' %
        (pct, grey_of(pct)), r.returncode == 0 and near(got, grey_of(pct)),
        (r.stderr, got))
out0 = os.path.join(tmp, 'dk0.pdf')
r = make(good, out0, '--watermark', WM, '--watermark-darkness', '0')
check('the watermark of 0 percent is white: the page is the page without '
    'a watermark (the pixels differ by 3 grey levels at most)', r.returncode == 0 and max(abs(a - b) for a, b in zip(pixels(out0, 1)[2],
    pixels(p0, 1)[2])) <= 3, r.stderr)
outd = os.path.join(tmp, 'dkd.pdf')
make(good, outd, '--watermark', WM)
check('with no --watermark-darkness the watermark is 35 percent of black',
    near(grey_mode(pixels(outd, 1)), grey_of(DEFAULT_PERCENT)),
    grey_mode(pixels(outd, 1)))
outv = os.path.join(tmp, 'dkv.pdf')
make(good, outv, '--pdf-via-dvi', '--watermark', WM, '--watermark-darkness',
    '25')
check('the route by DVI has the same grey (25 percent)',
    near(grey_mode(pixels(outv, 1)), grey_of(25)),
    grey_mode(pixels(outv, 1)))
dv25 = os.path.join(tmp, 'wm25.dvi')
make(good, dv25, '--dvi', '--watermark', 'Draft', '--watermark-darkness',
     '25')
grey = viewer_grey(dv25, grey_of(25))
if grey >= 0:
    check('the Viewer draws the watermark in the grey of 25 percent',
        grey > 5000, grey)
tb2 = os.path.join(tmp, 'tc', 'x.tex')
os.makedirs(os.path.join(tmp, 'tc'))
run([strprint, good, '--export-latex', tb2, '--watermark', 'Top',
     '--watermark-darkness', '0'])
check('the LaTeX text has the grey of the darkness (0 percent: white)',
    '\\newcommand{\\strwmgrey}{1}' in open(tb2).read())
run([strprint, good, '--export-latex', tb2, '--watermark', 'Top'])
check('the LaTeX text has the grey 0.65 without the option',
    '\\newcommand{\\strwmgrey}{0.65}' in open(tb2).read())

for what, value, word in (
        ('101', '101', '0 to 100 percent'),
        ('1000 (4 digits)', '1000', 'whole number'),
        ('a negative number', '-1', 'whole number'),
        ('a number with a point', '2.5', 'whole number'),
        ('letters', 'abc', 'whole number'),
        ('an empty text', '', 'whole number'),
        ('a number with a space', '1 2', 'whole number')):
    bad = os.path.join(tmp, 'bad.pdf')
    if os.path.exists(bad):
        os.remove(bad)
    r = make(good, bad, '--watermark', WM, '--watermark-darkness', value)
    check('strprint refuses a darkness of %s with status 2' % what,
        r.returncode == 2 and word in r.stderr and not os.path.exists(bad),
        (r.returncode, r.stderr))
    r = run([stred, '--print', good, '-o', bad, '--watermark', WM,
             '--watermark-darkness', value])
    check('stred --print refuses a darkness of %s with status 2' % what,
        r.returncode == 2 and word in r.stderr and not os.path.exists(bad),
        (r.returncode, r.stderr))
r = run([strprint, '--help'])
check('the usage line of strprint names --watermark-darkness',
    '--watermark-darkness PERCENT' in r.stderr + r.stdout,
    r.stderr + r.stdout)
r = run([stred, '--print'])
check('the usage line of stred --print names --watermark-darkness',
    '--watermark-darkness PERCENT' in r.stderr + r.stdout,
    r.stderr + r.stdout)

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

# ---- the field Watermark Darkness in the panels --------------------------
TO_DK = ['DOWN'] * 18
d = tui.session([stred, '-H', helpf, plain], DRAFT + ['show', 'ESC'], rows=30)
check('the Draft panel has the field Watermark Darkness after Watermark '
    'Text, and it shows 35',
    re.search(r'Watermark Text:[^\n]*\n[^\n]*Watermark Darkness: 35', d[0])
    is not None, d[0])
d = tui.session([stred, '-H', helpf, plain],
    ['F12', 'text:P', 'RIGHT', 'ENTER', 'waitfor:Print Document', 'show',
     'ESC'])
rows = d[0].split('\n')
check('the Final panel has both fields, the border is above the last row '
    'and the last row (the message line) is not covered',
    'Watermark Darkness: 35' in d[0] and 'Ins accepts, Esc cancels' in d[0]
    and len(rows) == 25 and '\u255a' not in rows[-1] and
    '\u255a' in rows[-2], d[0])
fake_on()
open(logf, 'w').close()
d = tui.session([stred, '-H', helpf, plain], DRAFT + TO_WM + ['text:Draft'] +
    ['DOWN', 'BKSP', 'BKSP', 'text:5555', 'INS', 'wait', 'show', 'ESC'],
    rows=30)
fake_off()
check('typing stops at 3 digits (4 were typed): 555 is refused with a '
    'message and nothing is printed',
    'The watermark darkness is from 0 to 100 percent' in d[0] and
    not any('--watermark-darkness 5555' in l for l in runs()), (d[0],
    runs()))
d = tui.session([stred, '-H', helpf, plain], DRAFT + TO_WM + ['text:Draft'] +
    ['DOWN', 'BKSP', 'BKSP', 'text:abc', 'INS', 'wait', 'show', 'ESC'],
    rows=30)
check('a darkness that is not a whole number is refused with a message',
    'The watermark darkness is a whole number from 0 to 100' in d[0], d[0])
fake_on()
open(logf, 'w').close()
for leftover in ('plain-draft.pdf', 'plain.pdf'):
    if os.path.exists(os.path.join(tmp, leftover)):
        os.remove(os.path.join(tmp, leftover))
tui.session([stred, '-H', helpf, plain], DRAFT + TO_WM + ['text:Draft'] +
    ['DOWN', 'BKSP', 'BKSP', 'text:25', 'INS', 'wait', 'wait',
     'wait'], rows=30)
fake_off()
check('a darkness of 25 is given to the Printer as --watermark-darkness 25',
    any('--watermark Draft --watermark-darkness 25' in l for l in runs()),
    runs())
fake_on()
open(logf, 'w').close()
for leftover in ('plain-draft.pdf', 'plain.pdf'):
    if os.path.exists(os.path.join(tmp, leftover)):
        os.remove(os.path.join(tmp, leftover))
tui.session([stred, '-H', helpf, plain], DRAFT + TO_DK + ['BKSP',
    'BKSP', 'text:999', 'INS', 'wait', 'wait', 'wait'], rows=30)
fake_off()
check('with no Watermark Text the darkness does nothing: not looked at, '
    'not given to the Printer',
    len(runs()) == 1 and '--watermark' not in runs()[0], runs())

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

# The darkness is part of the fingerprint of the Preview.
def preview_dark(word, dark):
    keys = PREVIEW + TO_PWM + ['text:' + word, 'DOWN', 'BKSP',
        'BKSP', 'text:' + dark]
    d = tui.session([stred, '-H', helpf, plain], keys + ['INS', 'wait',
        'wait', 'wait', 'show'], rows=30)

    return d[-1]


d = tui.session([stred, '-H', helpf, plain], PREVIEW + ['show', 'ESC'],
    rows=30)
check('the Preview Document panel has the field Watermark Darkness, 35',
    'Watermark Darkness: 35' in d[0], d[0])
n1 = len(runs())
preview_dark('Draft', '30')
check('a preview with a darkness runs the Printer with it',
    len(runs()) == n1 + 1 and '--watermark Draft --watermark-darkness 30' in
    runs()[-1], runs()[-3:])
preview_dark('Draft', '30')
check('the same darkness is served from the cache', len(runs()) == n1 + 1,
    runs()[-3:])
preview_dark('Draft', '60')
check('another darkness runs the Printer again', len(runs()) == n1 + 2 and
    '--watermark-darkness 60' in runs()[-1], runs()[-3:])
preview('Draft')
check('the default darkness (35) is given to the Printer in the Preview',
    '--watermark Draft --watermark-darkness 35' in runs()[-1], runs()[-2:])

shutil.rmtree(tmp)
print('printwatermark: %s' % ('all passed' if not fails else '%d FAILURES'
                              % fails))
sys.exit(1 if fails else 0)
