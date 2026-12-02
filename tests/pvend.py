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

"""The Viewers end with the Editor that opened them (W150,
docs/PREVIEW-OPEN.txt, section 1).  stred runs in a pty; the Printer and the
Viewer are stand-ins.  The Editor ends by its Quit command, by the loss of its
terminal, by SIGTERM and by SIGINT: in each case the Viewer is gone, and so
are its socket and the directory that it owned.  A Viewer that does not answer
the request QUIT gets SIGTERM, and one that ignores that too gets SIGKILL.  A
run of the automatic Preview that is going is stopped, with the whole process
group of the Printer.  An Editor with no Viewer ends as fast as before.  No
step waits for a time: each waits for a process, a file or a screen text, with
a limit.
"""
import sys as _s; _s.dont_write_bytecode = True
import fcntl, os, pty, select, shutil, signal, struct, tempfile, termios
import sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
bdir = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(bdir, 'term', 'stred'))
sample = os.environ.get('DOCSRC', os.path.join(root, 'tests', 'samples'))
helpf = os.environ.get('STRATA_HELP', os.path.join(bdir, 'strata.hlp'))
LIMIT = int(os.environ.get('PVEND_LIMIT', '30'))
fails = 0
tmp = tempfile.mkdtemp(prefix='pve')

# The name of a socket must fit an address (about 107 characters), and the
# Editor takes another folder for a name that does not fit: the socket folders
# are short folders under /tmp, removed at the end (mkdtemp makes mode 0700).
short_dirs = []
src_doc = os.path.join(sample, 'plan-title-table.doc')

VIEWER = r'''#!/usr/bin/env python3
# A stand-in for dviview that speaks the control protocol.  PVNOQUIT makes it
# refuse the request QUIT, PVHANG makes it refuse that and ignore SIGTERM.
import os, shutil, signal, socket, sys, time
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
hang = bool(os.environ.get('PVHANG'))
noquit = hang or bool(os.environ.get('PVNOQUIT'))


def note(s):
    with open(log, 'a') as f:
        f.write(s + '\n')


def drop(path):
    if path and os.path.basename(path).startswith('strpv.'):
        shutil.rmtree(path, ignore_errors=True)


def on_term(sig, frame):
    # As dviview does: remove what it owns and end.
    if hang:
        note('ignored %d' % sig)
        return
    try:
        os.unlink(opt.get('--control', ''))
    except OSError:
        pass
    drop(own)
    note('term %d' % os.getpid())
    os._exit(128 + sig)


signal.signal(signal.SIGTERM, on_term)
note('start %d %s' % (os.getpid(), dvi))
sock = opt['--control']
srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
srv.bind(sock)
os.chmod(sock, 0o600)
srv.listen(8)
fd = int(opt['--ready-fd'])
os.write(fd, b'R\n')
os.close(fd)
note('ready')
while True:
    try:
        c, _ = srv.accept()
    except InterruptedError:
        continue
    data = b''
    while not data.endswith(b'\n'):
        chunk = c.recv(4096)
        if not chunk:
            break
        data += chunk
    line = data.decode().rstrip('\n')
    quit_now = False
    if line.startswith('OPEN\t'):
        f = line.split('\t')
        note('open %s' % f[1])
        drop(own)
        own = f[2]
        c.sendall(b'OK 3 1\n')
    elif line in ('STALE', 'FRESH'):
        c.sendall(b'OK\n')
    elif line == 'PING':
        c.sendall(('OK %d\n' % os.getpid()).encode())
    elif line == 'QUIT' and not noquit:
        note('quit')
        c.sendall(b'OK\n')
        quit_now = True
    elif line == 'QUIT':
        note('quit refused')
        c.sendall(b'ERR not now\n')
    else:
        c.sendall(b'ERR unknown\n')
    c.close()
    if quit_now:
        break
os.unlink(sock)
drop(own)
note('end %d' % os.getpid())
'''

PRINTER = r'''#!/bin/bash
# A stand-in for strprint: a DVI file with a few bytes and no errors.  The
# run waits while the file PVGATE exists, and logs its process number.
out=""
errs=""

while [ "${#}" -gt 0 ]; do
    case "${1}" in
        -o) out="${2}"; shift ;;
        --errors) errs="${2}"; shift ;;
    esac

    shift
done

echo "printer ${$}" >> "${PVLOG}"

while [ -n "${PVGATE:-}" ] && [ -e "${PVGATE}" ]; do
    sleep 0.05
done

printf '\367\002' > "${out}"
head -c 200 /dev/zero >> "${out}"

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


def group_alive(pgid):
    """True while a process of the group is there (a zombie does not count)."""
    for name in os.listdir('/proc'):
        if not name.isdigit():
            continue
        try:
            with open('/proc/%s/stat' % name) as f:
                rest = f.read().split(')')[-1].split()
        except OSError:
            continue
        if rest[0] != 'Z' and int(rest[2]) == pgid:
            return True
    return False


class Ctx:
    n = 0

    def __init__(self, **env):
        Ctx.n += 1
        self.dir = os.path.join(tmp, 'c%d' % Ctx.n)
        os.makedirs(self.dir)
        self.tmpdir = os.path.join(self.dir, 'tmp')
        os.makedirs(self.tmpdir)
        self.vdir = tempfile.mkdtemp(prefix='pv', dir='/tmp')
        short_dirs.append(self.vdir)
        self.log = os.path.join(self.dir, 'log')
        open(self.log, 'w').close()
        self.gate = os.path.join(self.dir, 'gate')
        self.doc = os.path.join(self.dir, 'doc.doc')
        shutil.copy(src_doc, self.doc)
        self.env = {'TMPDIR': self.tmpdir, 'PVLOG': self.log,
            'STRATA_HOME': os.path.join(self.dir, 'home'),
            'STRATA_VIEW_DIR': self.vdir,
            'STRATA_STRPRINT': script(os.path.join(self.dir, 'printer.sh'),
                PRINTER),
            'STRATA_DVIVIEW': script(os.path.join(self.dir, 'viewer.py'),
                VIEWER),
            'XDG_RUNTIME_DIR': None, 'PVNOQUIT': None, 'PVHANG': None,
            'PVGATE': None, 'STRATA_AUTOPREVIEW_FLOOR_MS': None,
            'STRATA_NO_AUTOPREVIEW': '1'}
        self.env.update(env)

    def lines(self, word=None):
        out = open(self.log).read().split('\n')
        return [l for l in out if l and (word is None or
                l.split(' ')[0] == word)]

    def pids(self, word):
        return [int(l.split(' ')[1]) for l in self.lines(word)]

    def socks(self):
        return sorted(n for n in os.listdir(self.vdir) if n.endswith('.sock'))

    def leftovers(self):
        return sorted(os.listdir(self.tmpdir))


class Ed:
    """The Editor in a pty with a screen model."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.reaped = False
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
        if self.fd is None:
            time.sleep(sec)
            return False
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

    def preview(self, kind):
        """Preview the whole document or a block and wait until the Editor
        has shown the pages in a viewer."""
        before = len(self.ctx.lines('ready')) + len(self.ctx.lines('open'))
        self.keys({'document': DOCUMENT, 'block': BLOCK}[kind])

        def done():
            now = len(self.ctx.lines('ready')) + len(self.ctx.lines('open'))
            return now > before

        ok = self.until(done)
        self.until(lambda: 'Preview' in self.screen())
        return ok

    def exited(self, limit=LIMIT):
        """True when the Editor has ended (it is reaped here)."""
        if self.reaped:
            return True
        end = time.time() + limit
        while time.time() < end:
            r, _ = os.waitpid(self.pid, os.WNOHANG)
            if r == self.pid:
                self.reaped = True
                return True
            self.pump(0.05)
        return False

    def close(self):
        if not self.reaped:
            try:
                os.kill(self.pid, signal.SIGKILL)
            except OSError:
                pass
            tui.reap(self.pid, 10)
            self.reaped = True
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


DOCUMENT = ['F12', 'text:P', 'text:P', 'ENTER', 'INS']
BLOCK = ['F12', 'text:P', 'text:P', 'RIGHT', 'ENTER']
QUIT = ['F12', 'text:Q']


def ended(c, vpids, what, dirs=True):
    """The viewers are gone, with their sockets and what they owned.  A
    signal that ends the Editor cannot remove the directory of a run that was
    going (only calls that are safe in a signal handler are used): dirs is 0
    for that case."""
    gone = until(lambda: all(not pid_alive(p) for p in vpids))
    check('%s: the viewer is gone' % what, gone, c.lines())
    check('%s: its socket and the directory it owned are gone' % what,
          until(lambda: c.socks() == [] and (dirs == 0 or c.leftovers() ==
                                              [])), (c.socks(), c.leftovers()))


try:
    # ---- the Quit command ----------------------------------------------
    c = Ctx()
    ed = Ed(c)
    ok = ed.preview('document')
    check('the Preview opened a viewer', ok and len(c.pids('start')) == 1,
          c.lines())
    vpids = c.pids('start')
    ed.keys(QUIT)
    check('the Quit command ends the Editor', ed.exited(), ed.screen())
    ended(c, vpids, 'Quit')
    check('the viewer was asked to end (QUIT) and ended by itself',
          len(c.lines('quit')) == 1 and len(c.lines('end')) == 1 and
          c.lines('term') == [], c.lines())
    ed.close()

    # ---- a document and a block: two viewers ---------------------------
    c = Ctx()
    ed = Ed(c)
    ed.preview('document')
    ed.preview('block')
    vpids = c.pids('start')
    check('the document and the block have a viewer each', len(vpids) == 2 and
          len(c.socks()) == 2, (c.lines(), c.socks()))
    ed.keys(QUIT)
    ed.exited()
    ended(c, vpids, 'two viewers')
    check('both were asked to end', len(c.lines('quit')) == 2, c.lines())
    ed.close()

    # ---- the terminal is lost ------------------------------------------
    c = Ctx()
    ed = Ed(c)
    ed.preview('document')
    vpids = c.pids('start')
    os.close(ed.fd)
    ed.fd = None
    check('the Editor ends when its terminal is lost', ed.exited(), c.lines())
    ended(c, vpids, 'lost terminal')
    ed.close()

    # ---- SIGTERM and SIGINT --------------------------------------------
    for name, sig in (('SIGTERM', signal.SIGTERM), ('SIGINT', signal.SIGINT)):
        c = Ctx()
        ed = Ed(c)
        ed.preview('document')
        vpids = c.pids('start')
        os.kill(ed.pid, sig)
        check('%s ends the Editor' % name, ed.exited(), c.lines())
        ended(c, vpids, name)
        ed.close()

    # ---- a viewer that refuses QUIT gets SIGTERM -----------------------
    c = Ctx(PVNOQUIT='1')
    ed = Ed(c)
    ed.preview('document')
    vpids = c.pids('start')
    ed.keys(QUIT)
    check('the Editor ends although the viewer refuses QUIT', ed.exited(),
          c.lines())
    ended(c, vpids, 'refused QUIT')
    check('the viewer ended on SIGTERM', len(c.lines('term')) == 1 and
          c.lines().count('quit refused') == 1, c.lines())
    ed.close()

    # ---- a viewer that ignores SIGTERM too gets SIGKILL ----------------
    c = Ctx(PVHANG='1')
    ed = Ed(c)
    ed.preview('document')
    vpids = c.pids('start')
    t0 = time.time()
    ed.keys(QUIT)
    check('the Editor ends although the viewer ignores QUIT and SIGTERM',
          ed.exited(), c.lines())
    check('the Editor was not held for more than a few seconds',
          time.time() - t0 < 10, time.time() - t0)
    check('the viewer is killed', until(lambda: not pid_alive(vpids[0])),
          c.lines())
    check('it ignored SIGTERM', len(c.lines('ignored')) >= 1, c.lines())
    ed.close()

    # ---- an Editor with no viewer ends at once -------------------------
    c = Ctx()
    ed = Ed(c)
    t0 = time.time()
    ed.keys(QUIT)
    check('an Editor with no viewer ends', ed.exited(), ed.screen())
    check('and it is not held', time.time() - t0 < 3, time.time() - t0)
    ed.close()

    # ---- an automatic run that is going ---------------------------------
    c = Ctx(STRATA_AUTOPREVIEW_FLOOR_MS='300', STRATA_NO_AUTOPREVIEW=None,
            PVGATE=os.path.join(tmp, 'gate-auto'))
    ed = Ed(c)
    ed.preview('document')
    vpids = c.pids('start')
    open(c.env['PVGATE'], 'w').close()
    ed.keys(['text:Z'])
    got = until(lambda: len(c.lines('printer')) >= 2)
    check('the automatic run starts and waits at the gate', got, c.lines())
    pgid = c.pids('printer')[-1] if got else 0
    check('its Printer is running', pgid > 0 and group_alive(pgid), c.lines())
    os.kill(ed.pid, signal.SIGTERM)
    check('the Editor ends while the run goes', ed.exited(), c.lines())
    ended(c, vpids, 'automatic run', dirs=False)
    check('the Printer of the run and its whole group are gone',
          until(lambda: pgid > 0 and not group_alive(pgid)), c.lines())
    ed.close()
    os.unlink(c.env['PVGATE'])

    # ---- the Quit command while a run goes -------------------------------
    c = Ctx(STRATA_AUTOPREVIEW_FLOOR_MS='300', STRATA_NO_AUTOPREVIEW=None,
            PVGATE=os.path.join(tmp, 'gate-auto2'))
    ed = Ed(c)
    ed.preview('document')
    vpids = c.pids('start')
    open(c.env['PVGATE'], 'w').close()
    ed.keys(['text:Z'])
    got = until(lambda: len(c.lines('printer')) >= 2)
    pgid = c.pids('printer')[-1] if got else 0
    ed.keys(QUIT + ['ENTER'])
    check('Quit with a run that goes ends the Editor', ed.exited(),
          ed.screen())
    ended(c, vpids, 'Quit during a run')
    check('the Printer of the run and its whole group are gone',
          until(lambda: pgid > 0 and not group_alive(pgid)), c.lines())
    ed.close()
    os.unlink(c.env['PVGATE'])
finally:
    shutil.rmtree(tmp, ignore_errors=True)

    for d in short_dirs:
        shutil.rmtree(d, ignore_errors=True)

print('pvend: %s' % ('all passed' if fails == 0 else '%d FAILURES' % fails))
sys.exit(1 if fails else 0)
