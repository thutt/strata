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

"""The findings of the Writing Aids as markers, in the X11 window (worklist
W108, tried in the window of the Editor; docs/WWB-MARKERS.txt): the run from
the menu Tools, Writing, Marks, the markers drawn in a color of their own and
in the display modes Diamond and Hidden, Next finding and Previous finding
with the wrap, the keys Shift-F8 and Shift-F7, the lower pane of a finding
(Ctrl-F12) with the window of the focus marked by an arrow, Ctrl-W, typing in
the text while the pane is open, the refusal of a key in the pane, Esc, a click
on a marker, the pane after the window was made smaller, Clear this finding
and Clear all findings, and a second run that replaces the markers of the
first.  The Editor runs under Xvfb, the keys and the mouse come from xdotool,
and the screen is the text that the program writes to $STRATA_X11_DUMP; the
colors are read from the window.  The test waits for the redraw that follows
each key and never for a fixed time.  The document is the sample of the
Writing Tools Tutorial, which has 31 findings (tests/wtdoc.py checks that).

    STRATA_BUILD_DIR=... python3 -I -B tests/xwwbmark.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, shutil, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xdrive

x = xdrive.Drive()
SAMPLE = os.path.join(xdrive.ROOT, 'manual', 'samples', 'writing.doc')
doc = os.path.join(x.tmp, 'writing.doc')
shutil.copy(SAMPLE, doc)
FINDINGS = 31


def press(w, *keys):
    """The keys one by one, each followed by the redraw that it makes."""
    s = ''

    for k in keys:
        s = x.after(lambda k=k: x.key(w, k), limit=10)

    return s


def marks_menu(w, entry):
    """Tools, Writing, Marks and the entry (0 is Mark the findings)."""
    press(w, 'F12', 'Right', 'Right', 'Right', 'Right', 'Return', 'End',
          'Return', 'End', 'Return')
    s = x.screen()
    x.check('the box Findings in the Text is open', 'Findings in the Text' in
            s, x.flat(s)[:200])

    return press(w, *(['Down'] * entry + ['Return']))


def mark_document(w):
    marks_menu(w, 0)

    return press(w, 'Return')


def head(s):
    return x.rows(s)[0]


def markers_on_screen(s):
    return sum(line.count('[COM') for line in x.rows(s))


def first_marker(s):
    """The column and the row of the first marker that the screen shows."""
    for r, line in enumerate(x.rows(s)):
        c = line.find('[COM')

        if c >= 0:
            return c, r

    return None


def colors(w, c0, c1, r):
    """The colors of the character cells c0 to c1 (not included) of the row r
    with their number of pixels, the ground color left out."""
    cols, rows, cw, chh = x.meta(x.screen())['grid']
    pts = [(px, py) for py in range(r * chh, (r + 1) * chh)
           for px in range(c0 * cw, c1 * cw)]
    got = Counter(x.pixels(w, pts))

    return got


def ink(w, c0, c1, r, ground):
    got = colors(w, c0, c1, r)
    got.pop(ground, None)

    return got


def set_comment_mode(w, want):
    """Global, Marker, Marker Display Modes (1 of 3): the mode of the Comment
    marker, chosen with the space bar, and Ins accepts."""
    press(w, 'F12', 'Right', 'Return', 'Right', 'Right', 'Right', 'Return',
          'Prior', 'Down', 'Down', 'Down')

    for _ in range(8):
        s = x.screen()
        line = [t for t in x.rows(s) if 'Comment: [' in t]

        if line != [] and ('[' + want + ']') in line[0]:
            break

        press(w, 'space')

    x.check('the Comment marker has the display mode %s' % want,
            ('[' + want + ']') in ''.join(
                t for t in x.rows(x.screen()) if 'Comment: [' in t))

    return press(w, 'Insert')


try:
    p = x.start([os.path.join(xdrive.BINDIR, 'stred'), '-H', xdrive.HELP, doc])
    w = x.window()
    cols, rows, cw, chh = x.meta(x.screen())['grid']
    ground = x.pixel(w, cols * cw - 1, 4 * chh + chh // 2)

    # The run.
    s = mark_document(w)
    msg = x.message(s)
    x.check('the run marks the findings of the sample', msg ==
            '%d findings marked in the text' % FINDINGS, msg)
    x.check('the document is marked as changed', head(s).startswith(' *'),
            head(s))
    shown = markers_on_screen(s)
    x.check('the markers are on the screen', shown >= 10, shown)

    # The markers have a color of their own: not that of the text around.
    c, r = first_marker(s)
    mine = ink(w, c, c + 4, r, ground)
    text = ink(w, 3, c - 2, r, ground)
    mine_color = mine.most_common(1)[0][0] if mine else None
    text_color = text.most_common(1)[0][0] if text else None
    x.check('a marker is drawn in a color that the text does not have',
            mine_color is not None and mine_color != text_color,
            (mine_color, text_color))

    # A second run replaces the markers of the first.
    s = mark_document(w)
    x.check('a second run gives the same message', x.message(s) ==
            '%d findings marked in the text' % FINDINGS, x.message(s))
    x.check('a second run puts no marker twice', markers_on_screen(s) ==
            shown, (markers_on_screen(s), shown))

    # Next finding and Previous finding.
    press(w, 'shift+Home')
    s = marks_menu(w, 2)
    x.check('Previous finding at the start wraps to the last', x.message(s)
            .startswith('Wrapped to the end.  Finding %d of %d:' %
                        (FINDINGS, FINDINGS)), x.message(s))
    press(w, 'shift+Home')
    s = marks_menu(w, 1)
    x.check('Next finding goes to the first', x.message(s).startswith(
        'Finding 1 of %d: Wordy or misused phrase' % FINDINGS), x.message(s))
    x.check('the cursor is on the first marker', x.meta(s)['cursor'][:2] ==
            list(first_marker(s)), (x.meta(s)['cursor'], first_marker(s)))
    x.check('the header shows the place of the first finding',
            'Pos: 9' in head(s) and 'Sect: 1.1' in head(s), head(s))
    s = marks_menu(w, 1)
    x.check('Next finding goes to the second', x.message(s).startswith(
        'Finding 2 of %d:' % FINDINGS), x.message(s))

    # The keys of the comments reach the findings too.
    s = x.after(lambda: x.key(w, 'shift+F8'))
    x.check('Shift-F8 goes to the third comment', x.message(s) ==
            'Comment 3 of %d (Writing Aids finding)' % FINDINGS, x.message(s))
    s = x.after(lambda: x.key(w, 'shift+F7'))
    x.check('Shift-F7 goes back to the second comment', x.message(s) ==
            'Comment 2 of %d (Writing Aids finding)' % FINDINGS, x.message(s))

    # A click on a marker puts the cursor at its start, a click on the text
    # puts it where the click is.
    s = x.screen()
    c, r = first_marker(s)
    x.after(lambda: x.click(w, c + 6, r))
    s = x.screen()
    x.check('a click in a marker puts the cursor at the start of the marker',
            x.meta(s)['cursor'][:2] == [c, r], (x.meta(s)['cursor'], c, r))
    x.after(lambda: x.click(w, 5, r))
    s = x.screen()
    x.check('a click on the text puts the cursor on the character',
            x.meta(s)['cursor'][:2] == [5, r], (x.meta(s)['cursor'], 5, r))

    # The pane of a finding.
    marks_menu(w, 1)
    s = x.after(lambda: x.key(w, 'ctrl+F12'))
    status = [t for t in x.rows(s) if 'FINDING' in t]
    x.check('Ctrl-F12 opens the pane with the status FINDING', len(status)
            == 1, [t.strip()[:60] for t in x.rows(s)])
    x.check('the text has the focus: the arrow is on its status line',
            head(s).startswith('\u2192') and not status[0].startswith(
                '\u2192'), (head(s)[:30], status[:1]))
    flat = x.flat(s)
    x.check('the pane shows the rule, the measure and the advice',
            'Rule:' in flat and 'Measure:' in flat and 'Advice:' in flat,
            flat[-400:])
    x.check('the message line has the way to leave', x.message(s) ==
            'Finding: Ctrl-W goes to the pane, Esc closes it', x.message(s))
    s = x.after(lambda: x.key(w, 'ctrl+w'))
    status = [t for t in x.rows(s) if 'FINDING' in t]
    x.check('Ctrl-W gives the focus to the pane: the arrow moves',
            not head(s).startswith('\u2192') and status[0].lstrip(
                ' ').startswith('\u2192') or status[0].startswith('\u2192'),
            (head(s)[:30], status[:1]))
    s = x.after(lambda: x.key(w, 'q'))
    x.check('a key in the pane is refused', x.message(s) ==
            'The finding cannot be changed; Esc closes the pane', x.message(s))
    s = x.after(lambda: x.key(w, 'ctrl+w'))
    x.check('Ctrl-W gives the focus back to the text',
            head(s).startswith('\u2192'), head(s)[:30])
    s = x.after(lambda: x.type(w, 'XYZ'), lambda s: 'XYZ' in s)
    x.check('the text is edited while the finding is open', 'XYZ' in s and
            any('FINDING' in t for t in x.rows(s)), x.flat(s)[:200])
    s = x.after(lambda: x.key(w, 'Escape'))
    x.check('Esc closes the pane', not any('FINDING' in t for t in
                                           x.rows(s)), x.flat(s)[-300:])
    x.check('the message line has the message of the close',
            x.message(s) == 'Finding closed', x.message(s))

    # The pane after the window was made smaller.
    marks_menu(w, 1)
    x.after(lambda: x.key(w, 'ctrl+F12'))
    want = 600 // chh
    s = x.after(lambda: x.xdo('windowsize', w, str(cols * cw), '600'),
                lambda s: x.meta(s).get('grid', [0, 0])[1] == want)
    status = [t for t in x.rows(s) if 'FINDING' in t]
    cur = x.meta(s)['cursor']
    x.check('the window of 600 pixels keeps the pane', len(status) == 1,
            x.flat(s)[:200])
    x.check('the cursor is shown inside the smaller window',
            cur[2] == 1 and 0 <= cur[1] < want, cur)
    s = x.after(lambda: x.xdo('windowsize', w, str(cols * cw), str(rows *
                                                                    chh)),
                lambda s: x.meta(s).get('grid', [0, 0])[1] == rows)
    x.check('the window of the first size has its lines again',
            x.meta(s)['grid'][1] == rows, x.meta(s))
    press(w, 'Escape')

    # Clear this finding, Clear all findings.
    marks_menu(w, 1)
    s = marks_menu(w, 3)
    x.check('Clear this finding removes the marker', x.message(s) ==
            'Finding removed', x.message(s))
    press(w, 'shift+Home')
    s = marks_menu(w, 1)
    x.check('one finding less is left', x.message(s).startswith(
        'Finding 1 of %d:' % (FINDINGS - 1)), x.message(s))

    # The display modes of the Comment marker.
    s = set_comment_mode(w, 'Diamond')
    x.check('in the mode Diamond no marker text is shown',
            markers_on_screen(s) == 0, markers_on_screen(s))
    diamonds = sum(line.count('\u2666') for line in x.rows(s))
    x.check('in the mode Diamond the markers are diamonds', diamonds >= 10,
            diamonds)
    cur = x.meta(s)['cursor'][:2]
    spots = [(k, i) for i, line in enumerate(x.rows(s))
             for k in range(len(line)) if line[k] == '\u2666']
    c, r = [q for q in spots if list(q) != cur][0]
    got = ink(w, c, c + 1, r, ground)
    x.check('a diamond is drawn in the color of the markers',
            got.most_common(1)[0][0] == mine_color if got else False,
            (got.most_common(2), mine_color))
    s = marks_menu(w, 1)
    x.check('Next finding works with the diamonds', x.message(s).startswith(
        'Finding '), x.message(s))
    s = set_comment_mode(w, 'Hidden')
    x.check('in the mode Hidden nothing of a marker is shown',
            markers_on_screen(s) == 0 and '\u2666' not in s, x.flat(s)[:200])
    s = marks_menu(w, 1)
    x.check('Next finding works with hidden markers', x.message(s).startswith(
        'Finding '), x.message(s))
    s = set_comment_mode(w, 'Short')
    s = x.after(lambda: x.key(w, 'shift+Home'))
    x.check('in the mode Short the markers are shown again',
            markers_on_screen(s) >= 10, markers_on_screen(s))

    s = marks_menu(w, 5)
    x.check('Clear all findings says how many were removed', x.message(s) ==
            '%d findings removed' % (FINDINGS - 1), x.message(s))
    x.check('no marker is left', markers_on_screen(s) == 0,
            markers_on_screen(s))
finally:
    x.close()
