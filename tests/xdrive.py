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

"""The parts that the tests of the X11 Editor share when they wait for an
event and never for a fixed time (worklist W108, W118).

    import xdrive
    x = xdrive.Drive()             # Xvfb is started, or the test is skipped
    x.start(args)                  # a program on the display
    w = x.window()                 # the window of the Editor
    x.key(w, 'F12')                # keys, text and the mouse by xdotool
    s = x.wait(lambda s: ...)      # the screen text that fits, or the last
    x.close()                      # everything is stopped and removed

The screen is the text that the program writes to $STRATA_X11_DUMP after each
redraw.  Its lines that start with the byte 1 are not screen rows: 'cursor'
(column, row, shown), 'grid' (columns, rows, cell width, cell height) and
'draws' (the number of the redraws so far).  A wait that must see a new redraw
compares that number, so that it ends when the program has drawn and not after
a guessed time.  Every wait has a limit."""
import sys as _s; _s.dont_write_bytecode = True
import os, re, sys, time, shutil, struct, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BINDIR = os.environ.get('XBIN', os.path.join(
    os.environ.get('STRATA_BUILD_DIR', ''), 'x11'))
HELP = os.environ.get('STRATA_HELP', os.path.join(
    os.environ.get('STRATA_BUILD_DIR', ''), 'strata.hlp'))
LIMIT = 20.0


def skip(why):
    """End the test as skipped."""
    print('SKIP: %s' % why)
    sys.exit(0)


class Drive:
    """A virtual display with the programs of a test on it."""

    def __init__(self):
        for tool in ('Xvfb', 'xdotool', 'xkbcomp', 'xwd'):
            if shutil.which(tool) is None:
                skip('%s not installed' % tool)

        if not os.path.exists(os.path.join(BINDIR, 'stred')):
            skip('run `make x11` first')

        self.fails = 0
        self.procs = []
        self.tmp = tempfile.mkdtemp(prefix='xdrive')
        self.dump = os.path.join(self.tmp, 'dump')
        rd, wr = os.pipe()

        # Xvfb picks a display number that is free (-displayfd).  The server
        # is not reset when the last client leaves (-noreset): a reset would
        # bring back the key map that one_level_function_keys changes.
        self.xvfb = subprocess.Popen(
            ['Xvfb', '-noreset', '-displayfd', str(wr), '-screen', '0',
             '1280x1024x24'], stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, pass_fds=(wr,))
        os.close(wr)
        num = b''

        while not num.endswith(b'\n'):
            chunk = os.read(rd, 16)

            if chunk == b'':
                print('FAIL: Xvfb did not start')
                sys.exit(1)

            num += chunk

        os.close(rd)
        self.display = ':' + num.decode().strip()
        shadow = os.path.join(ROOT, 'tests', 'shadowbin')
        self.env = dict(
            os.environ, DISPLAY=self.display, STRATA_X11_DUMP=self.dump,
            PATH=shadow + ':' + os.environ.get('PATH', ''),
            XDG_CONFIG_HOME=os.path.join(self.tmp, 'cfg'),
            STRATA_HOME=os.path.join(self.tmp, 'strata-home'),
            SHELL='/bin/true')
        self.one_level_function_keys()

    def one_level_function_keys(self):
        """Give the function keys one level.  The key map of Xvfb gives each
        of F1 to F12 the symbols [F1, F1, F1, F1, XF86Switch_VT_1] on the
        type CTRL+ALT, and xdotool then presses Alt_L around the key, so that
        the program is sent Alt-F1 although the test asked for F1."""
        km = subprocess.run(
            ['xkbcomp', '-xkb', self.display, '-'], capture_output=True,
            text=True, timeout=LIMIT * 3).stdout
        km = re.sub(r'(key <FK\d\d> \{\s*)type= "CTRL\+ALT",\s*'
                    r'symbols\[Group1\]= \[\s*(F\d+),[^\]]*\]',
                    r'\1type= "ONE_LEVEL", symbols[Group1]= [ \2 ]', km)
        subprocess.run(['xkbcomp', '-w0', '-', self.display], input=km,
                       text=True, capture_output=True, timeout=LIMIT * 3)

    def xdo(self, *args):
        return subprocess.run(
            ['xdotool'] + list(args), env=self.env, capture_output=True,
            text=True, timeout=LIMIT * 3).stdout.strip()

    def start(self, args, cwd=None):
        """Run a program and wait until it has drawn its first screen."""
        if os.path.exists(self.dump):
            os.remove(self.dump)

        p = subprocess.Popen(args, env=self.env, cwd=cwd,
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        self.procs.append(p)
        self.wait(lambda s: s != '')

        return p

    def stop(self, p):
        p.terminate()

        try:
            p.wait(timeout=LIMIT)
        except subprocess.TimeoutExpired:
            p.kill()

    def window(self, name='stred'):
        end = time.time() + LIMIT

        while time.time() < end:
            found = self.xdo('search', '--name', '^%s$' % name)

            if found != '':
                return found.split()[0]

            time.sleep(0.05)

        return None

    def screen(self):
        try:
            with open(self.dump, encoding='utf-8') as f:
                return f.read()
        except OSError:
            return ''

    def wait(self, pred, limit=LIMIT):
        """The screen text that fits the test, or the last one when the limit
        is over."""
        end = time.time() + limit
        s = ''

        while time.time() < end:
            s = self.screen()

            if s != '' and pred(s):
                return s

            time.sleep(0.03)

        return s

    def draws(self):
        return self.meta(self.screen()).get('draws', [0])[0]

    def after(self, act, pred=None, limit=LIMIT):
        """Do act, then wait for a redraw that comes after it (and that fits
        pred when there is one), so that the text is that of the result."""
        before = self.draws()
        act()

        def newer(s):
            return self.meta(s).get('draws', [0])[0] > before and (
                pred is None or pred(s))

        return self.wait(newer, limit)

    @staticmethod
    def meta(s):
        m = {}

        for line in s.split('\n'):
            if line.startswith('\x01'):
                parts = line[1:].split()
                m[parts[0]] = [int(v) for v in parts[1:]]

        return m

    @staticmethod
    def rows(s):
        return [x for x in s.split('\n') if not x.startswith('\x01')]

    @staticmethod
    def flat(s):
        """The text of a screen on one line: the frames of boxes are dropped
        and the white space is one blank."""
        return ' '.join(re.sub('[\u2551\u2554\u2557\u255a\u255d\u2550]', ' ',
                               s).split())

    def message(self, s):
        """The message line: the last row of the screen that has text."""
        lines = [x for x in self.rows(s) if x.strip() != '']

        return lines[-1].strip() if lines else ''

    def key(self, w, *keys):
        subprocess.run(
            ['xdotool', 'key', '--window', w, '--delay', '30'] + list(keys),
            env=self.env, capture_output=True, timeout=LIMIT * 3)

    def type(self, w, text):
        subprocess.run(
            ['xdotool', 'type', '--window', w, '--delay', '20', text],
            env=self.env, capture_output=True, timeout=LIMIT * 3)

    def click(self, w, col, row):
        """Click on the character cell (col, row) of the screen."""
        grid = self.meta(self.screen()).get('grid', [80, 25, 10, 19])
        x = col * grid[2] + grid[2] // 2
        y = row * grid[3] + grid[3] // 2
        self.xdo('mousemove', '--window', w, str(x), str(y))
        self.xdo('click', '1')

    def pixel(self, w, x, y):
        """The color 0xRRGGBB of the pixel (x, y) of the window, as the X
        server shows it."""
        return self.pixels(w, [(x, y)])[0]

    def pixels(self, w, points):
        data = subprocess.run(['xwd', '-id', w, '-silent'], env=self.env,
                              capture_output=True, timeout=LIMIT * 3).stdout
        h = struct.unpack('>25I', data[:100])
        base = h[0] + h[19] * 12
        bpp = h[11] // 8
        out = []

        for x, y in points:
            off = base + y * h[12] + x * bpp
            v = int.from_bytes(data[off:off + bpp],
                               'little' if h[7] == 0 else 'big')
            rgb = 0

            for mask in (h[14], h[15], h[16]):
                shift = (mask & -mask).bit_length() - 1
                rgb = (rgb << 8) | (((v & mask) >> shift) * 255 //
                                    (mask >> shift))

            out.append(rgb)

        return out

    def size(self, w):
        """The width and the height of the window in pixels."""
        geo = self.xdo('getwindowgeometry', w)
        m = re.search(r'Geometry: (\d+)x(\d+)', geo)

        return (int(m.group(1)), int(m.group(2))) if m else (0, 0)

    def check(self, name, cond, extra=''):
        print(('ok   ' if cond else 'FAIL ') + name +
              ('' if cond else '\n' + str(extra)[-600:]))
        self.fails += 0 if cond else 1

    def close(self):
        """Stop everything, remove the files and end the test."""
        for q in self.procs:
            if q.poll() is None:
                q.terminate()

        self.xvfb.terminate()

        try:
            self.xvfb.wait(timeout=LIMIT)
        except subprocess.TimeoutExpired:
            self.xvfb.kill()

        shutil.rmtree(self.tmp, ignore_errors=True)
        print('%d failures' % self.fails)
        sys.exit(1 if self.fails else 0)
