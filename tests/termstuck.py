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

"""A signal ends the Editor although its terminal has stopped reading (W184).

stred runs on a pseudo-terminal whose other end is not read, and whose buffer
this script fills, so that the next write of the Editor waits.  SIGTERM,
SIGHUP and SIGINT then end it: while it waits for a key, and while a run of
Preview is going (the Printer is a stand-in that does not end by itself).
After each end the terminal has its line mode and its blocking writes again,
which the shell that shares it needs.
"""
import sys as _s; _s.dont_write_bytecode = True
import ctypes, fcntl, os, select, shutil, signal, struct, sys, tempfile
import termios, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
bdir = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(bdir, 'term', 'stred'))
sample = os.environ.get('DOCSRC', os.path.join(root, 'tests', 'samples'))
helpf = os.environ.get('STRATA_HELP', os.path.join(bdir, 'strata.hlp'))
LIMIT = 30
fails = 0
tmp = tempfile.mkdtemp(prefix='stuck')

PRINTER = '''#!/bin/sh
# A stand-in for strprint that runs until it is killed.
echo started >> "$STUCKLOG"
exec sleep 600
'''


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name +
          ('' if cond else '\n' + str(extra)))
    fails += 0 if cond else 1


def resize(fd, rows, cols):
    fcntl.ioctl(fd, termios.TIOCSWINSZ,
                struct.pack('HHHH', rows, cols, 0, 0))


class Editor:
    """The Editor on a pseudo-terminal of which this script holds both ends."""

    def __init__(self, number):
        self.dir = os.path.join(tmp, 'c%d' % number)
        os.makedirs(os.path.join(self.dir, 'tmp'))
        self.doc = os.path.join(self.dir, 'doc.doc')
        shutil.copy(os.path.join(sample, 'plan-title-table.doc'), self.doc)
        self.log = os.path.join(self.dir, 'log')
        open(self.log, 'w').close()
        printer = os.path.join(self.dir, 'printer.sh')

        with open(printer, 'w') as f:
            f.write(PRINTER)

        os.chmod(printer, 0o755)
        viewer = os.path.join(self.dir, 'viewer.sh')

        with open(viewer, 'w') as f:
            f.write('#!/bin/sh\nexit 0\n')

        os.chmod(viewer, 0o755)
        env = dict(os.environ, TERM='xterm', STUCKLOG=self.log,
                   TMPDIR=os.path.join(self.dir, 'tmp'),
                   STRATA_HOME=os.path.join(self.dir, 'home'),
                   STRATA_STRPRINT=printer, STRATA_DVIVIEW=viewer,
                   STRATA_NO_AUTOPREVIEW='1')
        self.master, self.slave = os.openpty()
        resize(self.master, 25, 80)
        self.screen = tui.Screen(25, 80)
        self.status = None
        self.pid = os.fork()

        if self.pid == 0:
            os.setsid()
            fcntl.ioctl(self.slave, termios.TIOCSCTTY, 0)

            for fd in (0, 1, 2):
                os.dup2(self.slave, fd)

            os.closerange(3, 256)
            os.execve(stred, [stred, '-H', helpf, self.doc], env)

        self.until(lambda: 'EDIT' in self.screen.dump())

    def read(self, seconds):
        if select.select([self.master], [], [], seconds)[0]:
            try:
                self.screen.feed(os.read(self.master, 65536))
            except OSError:
                pass

    def until(self, predicate):
        end = time.time() + LIMIT

        while time.time() < end and not predicate():
            self.read(0.05)

        return predicate()

    def keys(self, names):
        for k in names:
            text = k[5:] if k.startswith('text:') else tui.KEYS[k]
            os.write(self.master, text.encode())
            self.read(0.1)

    def stall(self):
        """Read no more, fill the buffer, and make the Editor draw."""
        libc = ctypes.CDLL(None)
        libc.ptsname.restype = ctypes.c_char_p
        fd = os.open(libc.ptsname(self.master),
                     os.O_WRONLY | os.O_NOCTTY | os.O_NONBLOCK)

        for size in (4096, 256, 16, 1):
            while True:
                try:
                    os.write(fd, b' ' * size)
                except BlockingIOError:
                    break

        os.close(fd)

        for i in range(4):
            resize(self.master, 24 - i % 2, 79 - i)
            time.sleep(0.3)

    def line_mode(self):
        """True when the terminal is in line mode, None when no setting can
        be read: a system hangs the terminal up when its leader ends."""
        for fd in (self.slave, self.master):
            try:
                return termios.tcgetattr(fd)[3] & termios.ICANON != 0
            except termios.error:
                continue

        return None

    def ended(self, seconds):
        """True when the Editor has ended.  Nothing is read meanwhile."""
        end = time.time() + seconds

        while self.status is None and time.time() < end:
            pid, status = os.waitpid(self.pid, os.WNOHANG)

            if pid == self.pid:
                self.status = status
            else:
                time.sleep(0.05)

        return self.status is not None

    def close(self):
        if self.status is None:
            os.kill(self.pid, signal.SIGKILL)
            tui.reap(self.pid, 10)

        os.close(self.master)
        os.close(self.slave)


def one(number, name, preview):
    ed = Editor(number)
    what = '%s %s' % (name, 'during a Preview' if preview else 'at the keys')

    if preview:
        ed.keys(['F12', 'text:P', 'text:P', 'ENTER', 'INS'])
        check('%s: the run of Preview started' % what,
              ed.until(lambda: os.path.getsize(ed.log) > 0),
              ed.screen.dump())

    ed.stall()
    there = not ed.ended(0.2)
    check('%s: the Editor is there while its terminal does not read' % what,
          there)

    # An Editor that has ended already is reaped: there is no process to
    # signal, and the failure above is the report.
    if not there:
        ed.close()
        return

    os.kill(ed.pid, getattr(signal, name))
    ok = ed.ended(10)
    check('%s: the signal ends the Editor' % what, ok)

    if ok:
        check('%s: it ended by that signal' % what,
              os.WIFSIGNALED(ed.status) and
              os.WTERMSIG(ed.status) == getattr(signal, name), ed.status)
        check('%s: the writes of the terminal block again' % what,
              fcntl.fcntl(ed.slave, fcntl.F_GETFL) & os.O_NONBLOCK == 0)
        mode = ed.line_mode()

        if mode is None:
            print('skip %s: the system gives no settings of a terminal '
                  'that has been hung up' % what)
        else:
            check('%s: the terminal has its line mode again' % what, mode)

    ed.close()


try:
    cases = 0

    for preview in (False, True):
        for name in ('SIGTERM', 'SIGHUP', 'SIGINT'):
            cases += 1
            one(cases, name, preview)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('termstuck: %s' % ('all passed' if fails == 0 else '%d FAILURES' % fails))
sys.exit(1 if fails else 0)
