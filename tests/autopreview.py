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

"""The automatic Preview (docs/AUTO-PREVIEW.txt): an open Viewer that is out of
date is made current again by the Editor when it has been idle.  stred runs in
a pty, the Printer and the Viewer are stand-ins (the Viewer logs what it is
asked).  The clock of the idle time is driven by the test through a file
(STRATA_TEST_AUTOCLOCK, debug builds), and each tick of the Editor is written
to STRATA_TEST_AUTOLOG with the clock value that it used, so that a check that
no run starts waits for the tick that decided and not for a time.  A release
build has no such clock: only the checks with the real clock run there.
"""
import sys as _s; _s.dont_write_bytecode = True
import fcntl, os, pty, select, shutil, signal, socket, struct, subprocess
import sys, tempfile, termios, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
bdir = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(bdir, 'term', 'stred'))
sample = os.environ.get('DOCSRC', os.path.join(root, 'tests', 'samples'))
helpf = os.environ.get('STRATA_HELP', os.path.join(bdir, 'strata.hlp'))
LIMIT = int(os.environ.get('PVOPEN_LIMIT', '30'))
fails = 0
tmp = tempfile.mkdtemp(prefix='pvo')
short_dirs = []
src_doc = os.path.join(sample, 'plan-title-table.doc')

VIEWER = r'''#!/usr/bin/env python3
# A stand-in for dviview that speaks the control protocol.
import os, shutil, socket, sys
a = sys.argv[1:]
dvi = a[0]
opt = {}
i = 1
while i < len(a):
    if a[i] in ('--report', '--control', '--own', '--ready-fd'):
        opt[a[i]] = a[i + 1]
        i += 2
    elif a[i] in ('--var', '--special'):
        i += 3
    else:
        i += 1
log = os.environ['PVLOG']
own = opt.get('--own', '')
life = int(os.environ.get('PVLIFE', '0'))


def note(s):
    with open(log, 'a') as f:
        f.write(s + '\n')


def send(c, text):
    try:
        c.sendall(text)
    except OSError as err:
        note('crash %s' % err)


def drop(path):
    if path and os.path.basename(path).startswith('strpv.'):
        shutil.rmtree(path, ignore_errors=True)


sys.stderr = open(log, 'a')
note('start %d %s' % (os.getpid(), dvi))
if '--control' not in opt:
    sys.exit(0)
sock = opt['--control']
srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
srv.bind(sock)
os.chmod(sock, 0o600)
srv.listen(8)
fd = int(opt['--ready-fd'])
os.write(fd, b'R\n')
os.close(fd)
note('ready')
served = 0
while True:
    c, _ = srv.accept()
    data = b''
    try:
        while not data.endswith(b'\n'):
            chunk = c.recv(4096)
            if not chunk:
                break
            data += chunk
    except OSError as err:
        note('crash %s' % err)
        c.close()
        continue
    line = data.decode().rstrip('\n')
    quit_now = False
    if line.startswith('OPEN\t'):
        f = line.split('\t')
        note('open %s' % f[1])
        if os.environ.get('PVBAD'):
            send(c, b'ERR the stand-in refuses\n')
        else:
            drop(own)
            own = f[2]
            if len(f) > 3 and f[3]:
                try:
                    open(f[3], 'w').close()
                except OSError as err:
                    note('crash %s' % err)
            send(c, b'OK 3 1\n')
            note('replied')
        served += 1
    elif line == 'STALE':
        note('stale')
        send(c, b'OK\n')
    elif line == 'FRESH':
        note('fresh')
        send(c, b'OK\n')
    elif line == 'PING':
        send(c, ('OK %d\n' % os.getpid()).encode())
    elif line == 'QUIT':
        note('quit')
        send(c, b'OK\n')
        quit_now = True
    else:
        send(c, b'ERR unknown\n')
    c.close()
    if quit_now or (life and served >= life):
        break
os.unlink(sock)
drop(own)
note('end %d' % os.getpid())
'''

WAITER = r'''#!/bin/bash
# A viewer that does not know the control channel: it logs how many arguments
# it got and waits until the file PVRELEASE exists.
echo "args ${#}" >> "${PVLOG}"
echo "start ${$} ${1}" >> "${PVLOG}"

while [ ! -e "${PVRELEASE}" ]; do
    sleep 0.1
done

echo "end ${$}" >> "${PVLOG}"
exit 0
'''

PRINTER = r'''#!/bin/bash
# A stand-in for strprint: a DVI file that has a few bytes, no errors; it
# fails when the document holds the text FAILNOW.
doc="${1}"
all_args="${*}"
out=""
errs=""

while [ "${#}" -gt 0 ]; do
    case "${1}" in
        -o) out="${2}"; shift ;;
        --errors) errs="${2}"; shift ;;
    esac

    shift
done

sum="$(sha256sum "${doc}" | cut -d' ' -f1)"
tokens="$(grep -a -o 'ZZ[0-9]*' "${doc}" | tr '\n' ',')"
nlines="$(wc -l < "${doc}")"
echo "run ${sum} ${tokens} lines=${nlines} args=${all_args}" >> "${PVLOG}"

# A gate: the run waits while the file PVGATE exists.
while [ -n "${PVGATE:-}" ] && [ -e "${PVGATE}" ]; do
    sleep 0.05
done

if grep -q FAILNOW "${doc}"; then
    echo "LaTeX error: the stand-in fails"
    exit 1
fi

printf '\367\002' > "${out}"
head -c 200 /dev/zero >> "${out}"
echo "pic" > "$(dirname "${out}")/picture.png"

if [ -n "${errs}" ]; then
    {
        echo "STRATA-ERRORS 1"
        echo "end errors=0 warnings=0 dropped=0 status=0"
    } > "${errs}"
fi

exit 0
'''


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def until(fn, limit=LIMIT):
    end = time.time() + limit
    v = fn()
    while not v and time.time() < end:
        time.sleep(0.05)
        v = fn()
    return v


def script(path, text):
    with open(path, 'w') as f:
        f.write(text)
    os.chmod(path, 0o755)
    return path


class Ctx:
    n = 0

    def __init__(self, **env):
        Ctx.n += 1
        self.dir = os.path.join(tmp, 'c%d' % Ctx.n)
        os.makedirs(self.dir)
        self.tmpdir = os.path.join(self.dir, 'tmp')
        os.makedirs(self.tmpdir)
        # A SHORT path, whatever TMPDIR is: the name of a socket must fit an
        # address.  mkdtemp makes it mode 0700.
        self.vdir = tempfile.mkdtemp(prefix='pv', dir='/tmp')
        short_dirs.append(self.vdir)
        self.log = os.path.join(self.dir, 'log')
        self.clock = os.path.join(self.dir, 'clock')
        self.tick = os.path.join(self.dir, 'tick')
        self.gate = os.path.join(self.dir, 'gate')
        open(self.log, 'w').close()
        open(self.tick, 'w').close()
        self.doc = os.path.join(self.dir, 'doc.doc')
        shutil.copy(src_doc, self.doc)
        self.env = {'TMPDIR': self.tmpdir, 'PVLOG': self.log,
            'STRATA_HOME': os.path.join(self.dir, 'home'),
            'STRATA_VIEW_DIR': self.vdir,
            'STRATA_STRPRINT': script(os.path.join(self.dir, 'printer.sh'),
                PRINTER),
            'STRATA_DVIVIEW': script(os.path.join(self.dir, 'viewer.py'),
                VIEWER),
            'XDG_RUNTIME_DIR': None, 'PVBAD': None, 'PVLIFE': None,
            'STRATA_NO_AUTOPREVIEW': None}
        self.env.update(env)

    def lines(self, word=None):
        out = open(self.log).read().split('\n')
        return [l for l in out if l and (word is None or
                l.split(' ')[0] == word)]

    def socks(self):
        return sorted(n for n in os.listdir(self.vdir) if n.endswith('.sock'))

    def leftovers(self):
        return sorted(os.listdir(self.tmpdir))


class Ed:
    """The Editor in a pty with a screen model."""

    def __init__(self, ctx):
        self.ctx = ctx
        saved = {}
        for k, v in ctx.env.items():
            saved[k] = os.environ.get(k)
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        try:
            os.environ['TERM'] = 'xterm'
            self.pid, self.fd = pty.fork()
            if self.pid == 0:
                os.execv(stred, [stred, '-H', helpf, ctx.doc])
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack('HHHH', 25, 80,
            0, 0))
        self.scr = tui.Screen(25, 80)
        self.until(lambda: len(self.scr.dump().strip()) > 0)

    def pump(self, sec=0.05):
        r, _, _ = select.select([self.fd], [], [], sec)
        if r:
            try:
                self.scr.feed(os.read(self.fd, 65536))
            except OSError:
                return False
        return True

    def until(self, pred, limit=LIMIT):
        end = time.time() + limit
        while time.time() < end:
            if pred():
                return True
            self.pump(0.05)
        return pred()

    def keys(self, names):
        for k in names:
            if k.startswith('text:'):
                os.write(self.fd, k[5:].encode())
            else:
                os.write(self.fd, tui.KEYS[k].encode())
            self.pump(0.02)

    def screen(self):
        return self.scr.dump()

    def type(self, text):
        """Type text and wait until it is on the screen: the Editor has
        then handled the keys, so the clock of the idle time (a file that
        the test writes next) is read after them and not before."""
        self.keys(['text:' + text])
        return self.until(lambda: text in self.screen().replace(' ', ''))

    def preview(self, kind):
        """Press the keys of a preview of the whole document, a block or a
        section, and wait until the Editor has shown the pages in a viewer
        (a start or an open that is new in the log) or has failed."""
        before = len(self.ctx.lines('ready')) + len(self.ctx.lines('replied'))
        runs = len(self.ctx.lines('run'))
        self.keys({'document': DOCUMENT, 'block': BLOCK,
                   'section': SECTION, 'watermark': WATERMARK}[kind])

        def done():
            now = len(self.ctx.lines('ready')) + len(self.ctx.lines('replied'))
            return now > before

        ok = self.until(done)
        self.until(lambda: 'Preview' in self.screen())
        return ok, len(self.ctx.lines('run')) - runs

    def alive(self):
        r, _ = os.waitpid(self.pid, os.WNOHANG)
        return r == 0

    def close(self):
        if self.alive():
            os.kill(self.pid, signal.SIGTERM)
        tui.reap(self.pid, 10)
        os.close(self.fd)


DOCUMENT = ['F12', 'text:P', 'text:P', 'ENTER', 'INS']
BLOCK = ['F12', 'text:P', 'text:P', 'RIGHT', 'ENTER']
SECTION = ['F12', 'text:P', 'text:P', 'RIGHT', 'RIGHT', 'ENTER']
# The panel of the document: the watermark Draft with the darkness 30.
WATERMARK = ['F12', 'text:P', 'text:P', 'ENTER'] + ['DOWN'] * 4 + [
    'text:Draft', 'DOWN', 'BKSP', 'BKSP', 'text:30', 'INS']


def request(sock, line, limit=10):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(limit)
    try:
        s.connect(sock)
        s.sendall(line.encode() + b'\n')
        data = b''
        while not data.endswith(b'\n'):
            chunk = s.recv(4096)
            if not chunk:
                break
            data += chunk
        return data.decode().rstrip('\n')
    except OSError:
        return None
    finally:
        s.close()


def pid_alive(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    try:
        with open('/proc/%d/stat' % pid) as f:
            return f.read().split(')')[-1].split()[0] != 'Z'
    except OSError:
        return False


def quit_viewers(ctx):
    """End every viewer that this context started, through its socket.  The
    sockets are in the private directory of the context, or, when a name
    would not fit a socket address (the long path of a temporary directory),
    in the directory that the Editor takes then (/tmp/strata-view-UID); the
    viewer is found by its process number, so that nothing of another run is
    touched."""
    pids = set()
    for line in ctx.lines('start'):
        pids.add(int(line.split(' ')[1]))
    dirs = [ctx.vdir, '/tmp/strata-view-%d' % os.getuid()]
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            if not name.endswith('.sock'):
                continue
            path = os.path.join(d, name)
            reply = request(path, 'PING', 2)
            if reply and reply.startswith('OK ') and \
                    int(reply.split(' ')[1]) in pids:
                request(path, 'QUIT')
    return until(lambda: len(ctx.lines('end')) >= len(ctx.lines('quit'))
                 and not any(pid_alive(p) for p in pids))


debug = os.environ.get('STRATA_BUILD_TYPE', 'debug' if '/debug' in
                       os.environ.get('STRATA_BUILD_DIR', '') else '') == \
    'debug'


def set_clock(c, ms):
    """The clock of the idle time (the file), written whole."""
    tmpf = c.clock + '.new'
    with open(tmpf, 'w') as f:
        f.write('%d\n' % ms)
    os.replace(tmpf, c.clock)


def ticks(c):
    return [l for l in open(c.tick).read().split('\n') if l]


def decided(c, ms):
    """Wait for the tick of the Editor that used the clock value ms; returns
    its line ('tick idle clock=N' or 'tick running clock=N'), or None."""
    want = ' clock=%d' % ms
    got = until(lambda: [l for l in ticks(c) if l.endswith(want)])

    return got[0] if got else None


def idle(line):
    """The look of the Editor used the clock value and had no run going: a
    run that the look started would show as 'running'."""
    return line is not None and 'idle' in line


def clock_env(c, **more):
    c.env.update({'STRATA_TEST_AUTOCLOCK': c.clock,
                  'STRATA_TEST_AUTOLOG': c.tick})
    c.env.update(more)
    set_clock(c, 1000)


def runs_of(c):
    return c.lines('run')


KEYN = [0]


def after_idle(ed, c, ms):
    """A key arrives at the clock value ms: the key stamps the idle time with
    the value that the file has."""
    set_clock(c, ms)
    KEYN[0] += 1
    ed.type('k%dk' % KEYN[0])


try:
    if not debug:
        print('SKIP: the clock of the test is in the debug build only')
    if debug:
        # ---- an out of date viewer is made current after the idle time -----
        c = Ctx()
        clock_env(c)
        ed = Ed(c)
        ok, runs = ed.preview('document')
        check('the first Preview opens one viewer with one run',
              ok and runs == 1 and len(c.lines('open')) +
              len(c.lines('ready')) >= 1, c.lines())
        base_runs = len(runs_of(c))
        ed.type('ZZ1')
        check('the change makes the viewer out of date (STALE)',
              until(lambda: len(c.lines('stale')) == 1), c.lines())

        # No run while keys keep arriving: every key is a new start of the
        # wait.  The clock is 1000; the floor is 2000 milliseconds.
        t = 1000
        for step in range(3):
            t += 1500
            after_idle(ed, c, t)
            line = decided(c, t)
            check('keys %d: the idle time is shorter than the floor, no '
                  'run' % step, idle(line) and
                  len(runs_of(c)) == base_runs, (line, c.lines()))
        # The idle time is complete once no key arrived for the floor.
        t += 2500
        set_clock(c, t)
        check('after the idle time the run starts and its pages are shown',
              until(lambda: len(c.lines('open')) >= 1 and
                    len(runs_of(c)) == base_runs + 1), c.lines())
        run = runs_of(c)[-1]
        check('the run was made on the new text', 'ZZ1' in run, run)
        check('the Editor stays at the cursor and has no message box',
              'ZZ1' in ed.screen() and 'Preview' not in ed.screen().split(
              '\n')[0], ed.screen())
        opens = len(c.lines('open'))

        # The viewer is current now: nothing more runs.
        t += 10000
        set_clock(c, t)
        line = decided(c, t)
        check('no run while the viewer is not out of date',
              idle(line) and len(runs_of(c)) == base_runs + 1 and
              len(c.lines('open')) == opens, (line, c.lines()))
        ed.type('ZZ2')
        t += 3000
        set_clock(c, t)
        check('a second change gives a second automatic run',
              until(lambda: len(runs_of(c)) == base_runs + 2 and
                    len(c.lines('open')) == opens + 1), c.lines())
        check('only one viewer was ever started',
              len(c.lines('start')) == 1, c.lines())
        quit_viewers(c)
        ed.close()

        # ---- the setting is off ----------------------------------------
        c = Ctx()
        clock_env(c, STRATA_NO_AUTOPREVIEW='1')
        ed = Ed(c)
        ok, runs = ed.preview('document')
        base_runs = len(runs_of(c))
        ed.type('ZZ1')
        t = 1000 + 10000
        set_clock(c, t)
        line = decided(c, t)
        check('with the setting off no run starts however long the Editor is '
              'idle', idle(line) and len(runs_of(c)) == base_runs,
              (line, c.lines()))
        quit_viewers(c)
        ed.close()

        # ---- the setting of the setup file is No ------------------------
        c = Ctx()
        clock_env(c)
        os.makedirs(os.path.join(c.dir, 'home'), exist_ok=True)
        with open(os.path.join(c.dir, 'home', 'config'), 'w') as f:
            f.write('autopreview=no\n')
        ed = Ed(c)
        ok, runs = ed.preview('document')
        base_runs = len(runs_of(c))
        ed.type('ZZ1')
        t = 11000
        set_clock(c, t)
        line = decided(c, t)
        check('Automatic Preview: No in the setup file: no run however long '
              'the Editor is idle', idle(line) and
              len(runs_of(c)) == base_runs, (line, c.lines()))
        quit_viewers(c)
        ed.close()

        # ---- a run that fails is discarded in silence ----------------------
        c = Ctx()
        clock_env(c)
        ed = Ed(c)
        ok, runs = ed.preview('document')
        base_runs = len(runs_of(c))
        opens = len(c.lines('open'))
        ed.type('FAILNOW')
        t = 5000
        set_clock(c, t)
        check('the failing text is run once', until(
              lambda: len(runs_of(c)) == base_runs + 1 and
              any(l.startswith('failed') for l in ticks(c))), c.lines())
        check('the Viewer is not given the pages of the failed run',
              len(c.lines('open')) == opens and len(c.lines('start')) == 1,
              c.lines())
        ed.keys(['text:A'])
        check('the Editor shows no box and takes keys',
              ed.until(lambda: 'FAILNOWA' in ed.screen().replace(' ', '')),
              ed.screen())
        t = 9000
        set_clock(c, t)
        # The text of the second run differs (a letter was typed); it fails
        # too.  Then nothing runs until the text changes again.
        check('a changed text is tried again', until(
              lambda: len(runs_of(c)) == base_runs + 2), c.lines())
        until(lambda: len([l for l in ticks(c) if l.startswith('failed')]) ==
              2)
        t = 20000
        set_clock(c, t)
        line = decided(c, t)
        check('a failed text that has not changed starts no loop of runs',
              idle(line) and len(runs_of(c)) == base_runs + 2,
              (line, c.lines()))
        # Take the failing text out: the run succeeds and the pages arrive.
        ed.keys(['BKSP'] * 9)
        ed.until(lambda: 'FAILNOW' not in ed.screen())
        t = 30000
        set_clock(c, t)
        check('after the text is repaired the viewer is made current',
              until(lambda: len(runs_of(c)) == base_runs + 3 and
                    len(c.lines('open')) == opens + 1), c.lines())
        quit_viewers(c)
        ed.close()

        # ---- a change during a run ---------------------------------------
        c = Ctx()
        clock_env(c, PVGATE=c.gate)
        ed = Ed(c)
        ok, runs = ed.preview('document')
        base_runs = len(runs_of(c))
        opens = len(c.lines('open'))
        open(c.gate, 'w').close()
        ed.type('ZZ1')
        t = 5000
        set_clock(c, t)
        check('the run starts and waits at the gate',
              until(lambda: len(runs_of(c)) == base_runs + 1), c.lines())
        ed.type('ZZ2')
        t = 20000
        set_clock(c, t)
        line = decided(c, t)
        check('no second run starts while one runs', line is not None and
              'running' in line and len(runs_of(c)) == base_runs + 1,
              (line, c.lines()))
        os.unlink(c.gate)
        check('the pages of the run are shown although the text changed',
              until(lambda: len(c.lines('open')) == opens + 1), c.lines())
        run = runs_of(c)[-1]
        check('the run had the copy of the start: ZZ1 and not ZZ2',
              'ZZ1' in run and 'ZZ2' not in run, run)
        check('the viewer is told that it is out of date again (the text '
              'changed during the run)', until(
              lambda: len(c.lines('stale')) >= 2), c.lines())
        t = 40000
        set_clock(c, t)
        check('a second run starts after the next idle time and has both',
              until(lambda: len(runs_of(c)) == base_runs + 2 and
                    'ZZ2' in runs_of(c)[-1]), c.lines())
        quit_viewers(c)
        ed.close()

        # ---- ten failed runs in a row turn the automatic Preview off ------
        c = Ctx()
        clock_env(c)
        ed = Ed(c)
        ok, runs = ed.preview('document')
        base_runs = len(runs_of(c))
        ed.type('FAILNOW')
        t = 1000
        for n in range(1, 11):
            ed.type('x')
            t += 5000
            set_clock(c, t)
            until(lambda: len(runs_of(c)) == base_runs + n)
            until(lambda: len([l for l in ticks(c)
                               if l.startswith('failed')]) >= n)
        check('ten runs are made and fail', len(runs_of(c)) == base_runs + 10,
              c.lines())
        ed.type('x')
        t += 5000
        set_clock(c, t)
        line = decided(c, t)
        check('the eleventh changed text is not run: the automatic Preview '
              'is off', idle(line) and len(runs_of(c)) == base_runs + 10,
              (line, c.lines()))
        ed.keys(['BKSP'] * 18)
        ed.until(lambda: 'FAILNOW' not in ed.screen())
        t += 5000
        set_clock(c, t)
        line = decided(c, t)
        check('a repaired text is not run while the automatic Preview is off',
              idle(line) and len(runs_of(c)) == base_runs + 10,
              (line, c.lines()))
        ok, runs = ed.preview('document')
        ed.type('ZZ1')
        t += 5000
        set_clock(c, t)
        check('a Preview that is asked for turns the automatic Preview on '
              'again', until(lambda: len(runs_of(c)) > base_runs + 10 and
                             'ZZ1' in runs_of(c)[-1]), c.lines())
        quit_viewers(c)
        ed.close()

        # ---- moving the cursor does not hold the run back ----------------
        c = Ctx()
        clock_env(c)
        ed = Ed(c)
        ok, runs = ed.preview('document')
        base_runs = len(runs_of(c))
        ed.type('ZZ1')
        set_clock(c, 3500)
        ed.keys(['LEFT', 'LEFT', 'UP'])
        set_clock(c, 3600)
        check('keys that only move the cursor do not restart the idle time',
              until(lambda: len(runs_of(c)) == base_runs + 1 and
                    'ZZ1' in runs_of(c)[-1]), c.lines())
        quit_viewers(c)
        ed.close()

        # ---- a Block viewer follows its block ----------------------------
        c = Ctx()
        clock_env(c)
        ed = Ed(c)
        ok, runs = ed.preview('block')
        first = runs_of(c)[-1]
        base_runs = len(runs_of(c))
        ed.type('ZZ1')
        t = 6000
        set_clock(c, t)
        check('the Block viewer is made current by a run of its block',
              until(lambda: len(runs_of(c)) == base_runs + 1), c.lines())
        run = runs_of(c)[-1]
        lines_of = lambda s: int(s.split('lines=')[1].split(' ')[0])
        check('the run is of the block (the same size as the Preview of the '
              'block, not that of the document)',
              lines_of(run) - lines_of(first) <= 2, (first, run))
        check('the run has the typed text', 'ZZ1' in run, run)
        quit_viewers(c)
        ed.close()

        # ---- a Section viewer of a structured document follows ------------
        # The item of a section holds no block: the headline block that
        # follows it carries the identity of the section (the manual).
        c = Ctx()
        clock_env(c)
        ed = Ed(c)
        ed.keys(['A-F7', 'DOWN', 'DOWN', 'ENTER'])
        ed.until(lambda: 'Section' in ed.screen())
        ed.keys(['text:1', 'ENTER'])
        ed.until(lambda: 'Sect: 1' in ed.screen())
        ok, runs = ed.preview('section')
        check('a Preview of a section of a structured document opens a '
              'viewer', ok and runs == 1, c.lines())
        first = runs_of(c)[-1]
        base_runs = len(runs_of(c))
        ed.type('ZZ1')
        t = 6000
        set_clock(c, t)
        check('the Section viewer is made current by a run of its section',
              until(lambda: len(runs_of(c)) == base_runs + 1), c.lines())
        run = runs_of(c)[-1]
        check('the run is of the section (not of the document)',
              lines_of(run) - lines_of(first) <= 2, (first, run))
        check('the run has the typed text', 'ZZ1' in run, run)
        quit_viewers(c)
        ed.close()

        # ---- the settings of the run that opened the viewer ---------------
        c = Ctx()
        clock_env(c)
        ed = Ed(c)
        ok, runs = ed.preview('watermark')
        first = runs_of(c)[-1]
        check('the explicit Preview gave the watermark to the Printer',
              '--watermark Draft --watermark-darkness 30' in first, first)
        ed.type('ZZ1')
        t = 6000
        set_clock(c, t)
        until(lambda: len(runs_of(c)) == 2)
        run = runs_of(c)[-1]
        check('the automatic run has the same watermark and darkness',
              '--watermark Draft --watermark-darkness 30' in run, run)
        quit_viewers(c)
        ed.close()

        # ---- a Block viewer follows its block, not the cursor --------------
        c = Ctx()
        clock_env(c)
        ed = Ed(c)
        ok, runs = ed.preview('block')
        first = runs_of(c)[-1]
        ed.keys(['PGDN', 'PGDN', 'PGDN'])
        ed.type('ZZ9')
        t = 6000
        set_clock(c, t)
        check('the run of the Block viewer is made',
              until(lambda: len(runs_of(c)) == 2), c.lines())
        run = runs_of(c)[-1]
        check('and is still the block, though the cursor is in another one',
              lines_of(run) - lines_of(first) <= 2 and 'ZZ9' not in run,
              (first, run))
        quit_viewers(c)
        ed.close()

        # ---- the block of a viewer cannot be found: nothing runs -----------
        c = Ctx()
        clock_env(c)
        ed = Ed(c)
        ed.keys(['PGDN', 'PGDN', 'PGDN', 'F2', 'DOWN', 'ENTER'])
        ok, runs = ed.preview('block')
        base_runs = len(runs_of(c))
        stales = len(c.lines('stale'))
        ed.keys(['text:\x1a'])
        check('the Undo that takes the block away makes the viewer out of '
              'date', until(lambda: len(c.lines('stale')) == stales + 1),
              c.lines())
        t = 6000
        set_clock(c, t)
        line = decided(c, t)
        check('a block that is gone is not found again: no run, the viewer '
              'stays out of date', idle(line) and
              len(runs_of(c)) == base_runs, (line, c.lines()))
        quit_viewers(c)
        ed.close()

    # ---- the real clock (every build) -----------------------------------
    # The floor is made short by the environment; the test waits for the
    # event (the Viewer double is asked to show the pages), with a limit.
    c = Ctx(STRATA_AUTOPREVIEW_FLOOR_MS='300')
    ed = Ed(c)
    ok, runs = ed.preview('document')
    base_runs = len(runs_of(c))
    opens = len(c.lines('open'))
    ed.type('ZZ1')
    check('real clock: the viewer is made current by itself after the '
          'idle time', until(lambda: len(c.lines('open')) == opens + 1 and
          len(runs_of(c)) == base_runs + 1), c.lines())
    check('real clock: the run was made on the new text',
          'ZZ1' in runs_of(c)[-1], runs_of(c))
    quit_viewers(c)
    ed.close()

    # ---- the setting of the setup file turns it off (every build) --------
    c = Ctx(STRATA_AUTOPREVIEW_FLOOR_MS='300')
    os.makedirs(os.path.join(c.dir, 'home'), exist_ok=True)
    with open(os.path.join(c.dir, 'home', 'config'), 'w') as f:
        f.write('autopreview=no\n')
    ed = Ed(c)
    ok, runs = ed.preview('document')
    base_runs = len(runs_of(c))
    ed.type('ZZ1')
    # The Editor is told by a second key that the first was served; the
    # run, if it was to be made, starts 300 milliseconds after the last key
    # and would be seen as soon as the Editor goes on.  The check waits for
    # an event instead: a later Preview, which is explicit, runs the Printer
    # exactly once more.
    ok, runs = ed.preview('document')
    check('Automatic Preview: No in the setup file: no run before the '
          'explicit Preview', ok and runs == 1 and len(runs_of(c)) ==
          base_runs + 1, c.lines())
    quit_viewers(c)
    ed.close()
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    for d in short_dirs:
        shutil.rmtree(d, ignore_errors=True)

print('autopreview: %s' % ('all passed' if fails == 0 else '%d FAILURES' %
      fails))
sys.exit(1 if fails else 0)
