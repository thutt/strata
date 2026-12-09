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

"""Preview that stays open (docs/PREVIEW-OPEN.txt): stred runs in a pty, the
Printer and the Viewer are stand-ins.  The Viewer stand-in speaks the control
protocol and logs what it is asked, so that the test sees how many viewers
were started and what each was told.  No step waits for a time: each waits
for a line of the log or a text on the screen, with a limit.
"""
import sys as _s; _s.dont_write_bytecode = True
import fcntl, os, pty, select, shutil, signal, socket, struct, subprocess
import stat, sys, tempfile, termios, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostsys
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
# The sockets of the Viewers are in folders under a SHORT path, whatever
# TMPDIR is: the name of a socket must fit an address (about 107 characters),
# and the Editor takes another folder for a name that does not fit.  The
# folders are removed at the end (mkdtemp makes them mode 0700).
short_dirs = []
src_doc = os.path.join(sample, 'plan-title-table.doc')

VIEWER = r'''#!/usr/bin/env python3
# A stand-in for dviview that speaks the control protocol.
import os, shutil, signal, socket, sys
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


def on_term(sig, frame):
    # As dviview does: remove what it owns and end.
    try:
        os.unlink(opt.get('--control', ''))
    except OSError:
        pass
    drop(own)
    note('end %d' % os.getpid())
    os._exit(128 + sig)


signal.signal(signal.SIGTERM, on_term)
sys.stderr = open(log, 'a')
note('start %d %s' % (os.getpid(), dvi))
if '--control' not in opt:
    sys.exit(0)
sock = opt['--control']
note('control %s' % sock)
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
out=""
errs=""

while [ "${#}" -gt 0 ]; do
    case "${1}" in
        -o) out="${2}"; shift ;;
        --errors) errs="${2}"; shift ;;
    esac

    shift
done

echo "run $(sha256sum "${doc}" | cut -d' ' -f1)" >> "${PVLOG}"

if grep -q FAILNOW "${doc}"; then
    exit 1
fi

printf '\367\002' > "${out}"
dd if=/dev/zero bs=200 count=1 2>/dev/null >> "${out}"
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

    def __init__(self, fallback=False, **env):
        Ctx.n += 1
        self.dir = os.path.join(tmp, 'c%d' % Ctx.n)
        os.makedirs(self.dir)
        self.tmpdir = os.path.join(self.dir, 'tmp')
        os.makedirs(self.tmpdir)
        if fallback:
            # The Editor gets a name that is too long for a socket and takes
            # the folder of the user in /tmp: see view_dir() in preview.c.
            self.long_dir = os.path.join(self.dir, 'v' * 60, 'w' * 60)
            os.makedirs(self.long_dir, mode=0o700)
            self.vdir = fallback_dir()
        else:
            self.vdir = tempfile.mkdtemp(prefix='pv', dir='/tmp')
            short_dirs.append(self.vdir)
            self.long_dir = self.vdir
        self.shared = fallback
        self.log = os.path.join(self.dir, 'log')
        open(self.log, 'w').close()
        self.doc = os.path.join(self.dir, 'doc.doc')
        shutil.copy(src_doc, self.doc)
        self.env = {'TMPDIR': self.tmpdir, 'PVLOG': self.log,
            'STRATA_HOME': os.path.join(self.dir, 'home'),
            'STRATA_VIEW_DIR': self.long_dir,
            'STRATA_STRPRINT': script(os.path.join(self.dir, 'printer.sh'),
                PRINTER),
            'STRATA_DVIVIEW': script(os.path.join(self.dir, 'viewer.py'),
                VIEWER),
            'XDG_RUNTIME_DIR': None, 'PVBAD': None, 'PVLIFE': None}
        self.env.update(env)

    def lines(self, word=None):
        out = open(self.log).read().split('\n')
        return [l for l in out if l and (word is None or
                l.split(' ')[0] == word)]

    def socks(self):
        names = sorted(n for n in os.listdir(self.vdir)
                       if n.endswith('.sock'))
        if not self.shared:
            return names

        # The folder is shared by every run of the user: only the sockets
        # that the stand-ins of this context noted are its own.
        own = [l.split(' ', 1)[1] for l in self.lines('control')]
        return [n for n in names if os.path.join(self.vdir, n) in own]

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

    def preview(self, kind):
        """Press the keys of a preview of the whole document, a block or a
        section, and wait until the Editor has shown the pages in a viewer
        (a start or an open that is new in the log) or has failed."""
        before = len(self.ctx.lines('ready')) + len(self.ctx.lines('replied'))
        runs = len(self.ctx.lines('run'))
        self.keys({'document': DOCUMENT, 'block': BLOCK,
                   'section': SECTION}[kind])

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


def fallback_dir():
    """The folder that the Editor takes when the name of a socket is too
    long, as view_dir() in src/preview.c names it."""
    return '/tmp/strata-view-%d' % os.getuid()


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
    one = hostsys.process(pid)
    return one is not None and one[0] != 'Z'


def quit_viewers(ctx):
    """End every viewer of the context through its socket."""
    for name in ctx.socks():
        request(os.path.join(ctx.vdir, name), 'QUIT')
    return until(lambda: not ctx.socks() and
                 len(ctx.lines('end')) >= len(ctx.lines('quit')))


try:
    # ---- one viewer, the Editor goes on, a second preview updates it -------
    c = Ctx()
    ed = Ed(c)
    ok, runs = ed.preview('document')
    check('the first Preview starts one viewer', ok and
          len(c.lines('start')) == 1, c.lines())
    check('the Printer ran once', runs == 1, c.lines())
    check('the control socket is in the private directory, one for the '
          'document', len(c.socks()) == 1, c.socks())
    check('the private directory is mode 700', oct(os.stat(c.vdir).st_mode &
          0o777) == '0o700')
    ed.keys(['text:QQQ'])
    check('the Editor takes keys while the viewer is open',
          ed.until(lambda: 'QQQ' in ed.screen()), ed.screen())
    check('the first change is told to the viewer (STALE), once',
          until(lambda: len(c.lines('stale')) == 1), c.lines())
    ed.keys(['text:RRR'])
    ed.until(lambda: 'RRRQQQ' in ed.screen().replace(' ', '') or
             'RRR' in ed.screen())
    check('a second change tells nothing more', len(c.lines('stale')) == 1,
          c.lines())
    ok, runs = ed.preview('document')
    check('a second Preview of the document starts no second viewer',
          ok and len(c.lines('start')) == 1 and len(c.lines('open')) == 1,
          c.lines())
    check('the document was changed, so the Printer ran again', runs == 1,
          c.lines())
    opened = c.lines('open')[0].split(' ', 1)[1]
    check('the new pages are in a directory of their own, with the picture '
          'that the Printer copied', os.path.basename(os.path.dirname(opened))
          .startswith('strpv.') and os.path.exists(os.path.join(
          os.path.dirname(opened), 'picture.png')), opened)
    ed.keys(['text:SSS'])
    check('after the second Preview the first change is told again',
          until(lambda: len(c.lines('stale')) == 2), c.lines())

    # A Preview that finds nothing changed shows the cached pages.
    ok, runs = ed.preview('document')
    ok, runs = ed.preview('document')
    check('a Preview of an unchanged document runs no Printer', runs == 0,
          c.lines())
    cached = c.lines('open')[-1].split(' ', 1)[1]
    check('the viewer gets a copy of the cached pages, not the cache entry',
          'preview-cache' not in cached and
          os.path.basename(os.path.dirname(cached)).startswith('strpv.'),
          cached)
    check('still one viewer', len(c.lines('start')) == 1, c.lines())

    # The failing Preview keeps the viewer.
    n_open = len(c.lines('open'))
    ed.keys(['text:FAILNOW'])
    ed.until(lambda: 'FAILNOW' in ed.screen())
    ed.keys(DOCUMENT)
    check('a Preview that fails keeps the viewer and tells it nothing '
          'but the change',
          # The message comes when the run is over.  Until then the Editor
          # draws, and it must be read from and not be sent a signal.
          ed.until(lambda: 'Preview failed' in ed.screen())
          and len(c.lines('open')) == n_open and
          len(c.lines('start')) == 1, (c.lines(), ed.screen()))
    check('and it is alive', request(os.path.join(c.vdir, c.socks()[0]),
          'PING') is not None)

    # The Editor ends: the viewer ends with it (W150, tests/pvend.py).
    vpid = int(c.lines('start')[0].split(' ')[1])
    ed.close()
    check('the viewer ended when the Editor ended', until(
          lambda: not pid_alive(vpid)), c.lines())
    check('and its socket and the directory it owned are gone',
          until(lambda: c.socks() == [] and c.leftovers() == []),
          (c.socks(), c.leftovers()))

    # ---- a block and a section have viewers of their own -------------------
    c = Ctx()
    ed = Ed(c)
    ed.preview('document')
    ed.preview('block')
    ed.preview('section')
    check('document, block and section have a viewer each: three starts '
          'and three sockets', len(c.lines('start')) == 3 and
          len(c.socks()) == 3, (c.lines(), c.socks()))
    ed.preview('block')
    check('a second Preview of the block updates the viewer of the block',
          len(c.lines('start')) == 3 and len(c.lines('open')) == 1,
          c.lines())
    ed.close()
    check('all three ended when the Editor ended', until(
          lambda: not c.socks() and len(c.lines('end')) == 3),
          (c.socks(), c.lines()))
    check('nothing is left', until(lambda: c.leftovers() == []),
          c.leftovers())

    # ---- a viewer that the person closed: the next Preview starts a new one
    c = Ctx(PVLIFE='1')
    ed = Ed(c)
    ed.preview('document')
    ed.preview('document')
    check('the viewer that ended after its first request (closed by the '
          'person) is gone', until(lambda: len(c.lines('end')) == 1) and
          c.socks() == [], (c.lines(), c.socks()))
    ed.preview('document')
    check('the next Preview starts a new viewer', len(c.lines('start')) == 2,
          c.lines())
    ed.close()
    quit_viewers(c)

    # ---- the viewer refuses the new pages ----------------------------------
    c = Ctx(PVBAD='1')
    ed = Ed(c)
    ed.preview('document')
    ed.preview('document')
    check('a viewer that refuses the new pages: the message line shows it '
          'and no second viewer is started',
          ed.until(lambda: 'cannot show the new pages' in ed.screen()) and
          len(c.lines('start')) == 1 and len(c.lines('open')) == 1,
          (c.lines(), ed.screen()))
    check('the directory of the refused pages is removed, the one of the '
          'viewer stays', len(c.leftovers()) == 1, c.leftovers())
    ed.close()
    quit_viewers(c)

    # ---- the viewer of another Editor process ------------------------------
    c = Ctx()
    ed = Ed(c)
    ed.preview('document')
    vpid = int(c.lines('start')[0].split(' ')[1])
    ed2 = Ed(c)
    # A second Editor of the same document finds the viewer of the first.
    ed2.preview('document')
    check('another Editor process of the same document finds the open '
          'viewer through its socket', len(c.lines('start')) == 1 and
          len(c.lines('open')) == 1, c.lines())
    ed2.close()
    check('the Editor that did not start the viewer leaves it open',
          pid_alive(vpid) and request(os.path.join(c.vdir, c.socks()[0]),
          'PING') == 'OK %d' % vpid, c.lines())
    ed.close()
    check('the Editor that started it ends it', until(
          lambda: not pid_alive(vpid)), c.lines())
    quit_viewers(c)

    # ---- a socket that nobody listens at is replaced -----------------------
    c = Ctx()
    ed = Ed(c)
    ed.preview('document')
    name = c.socks()[0]
    vpid = int(c.lines('start')[0].split(' ')[1])
    os.kill(vpid, signal.SIGKILL)
    until(lambda: not pid_alive(vpid))
    check('a viewer that was killed left its socket file',
          os.path.exists(os.path.join(c.vdir, name)))
    ed.preview('document')
    check('the next Preview starts a new viewer in its place',
          len(c.lines('start')) == 2 and request(os.path.join(c.vdir, name),
          'PING') is not None, c.lines())
    ed.close()
    quit_viewers(c)

    # ---- the preview mode of the Editor waits for the viewer ---------------
    release = os.path.join(tmp, 'release')
    c = Ctx(PVRELEASE=release, STRATA_DVIVIEW=script(os.path.join(tmp,
        'waiter.sh'), WAITER))
    saved = {}
    for k, v in c.env.items():
        saved[k] = os.environ.get(k)
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    try:
        os.environ['TERM'] = 'xterm'
        pid, fd = pty.fork()
        if pid == 0:
            os.execv(stred, [stred, '-H', helpf, '--preview', c.doc])
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', 25, 80, 0, 0))

    def drain():
        r, _, _ = select.select([fd], [], [], 0.05)
        if r:
            try:
                os.read(fd, 65536)
            except OSError:
                pass
        return True

    got = until(lambda: drain() and len(c.lines('start')) == 1)
    check('stred --preview starts the viewer with no control option: the '
          'file, --report and its file', got and
          c.lines('args') == ['args 3'], c.lines())
    r, _ = os.waitpid(pid, os.WNOHANG)
    check('stred --preview waits while the viewer is open', r == 0)
    open(release, 'w').close()
    ended = until(lambda: drain() and os.waitpid(pid, os.WNOHANG)[0] == pid)
    check('and returns when the viewer ends', bool(ended), c.lines())
    os.close(fd)
    check('nothing is left of the preview mode', until(
          lambda: c.leftovers() == []), c.leftovers())

    # ---- a name that is too long for a socket: the folder of the user ------
    fb = fallback_dir()
    st = os.lstat(fb) if os.path.lexists(fb) else None
    if st is not None and (not stat.S_ISDIR(st.st_mode) or
                           st.st_uid != os.getuid() or
                           st.st_mode & 0o077):
        print('SKIP: %s exists and is not a private folder of this user, '
              'the fallback is not tested' % fb)
    else:
        c = Ctx(fallback=True)
        check('the name given to the Editor is longer than a socket name '
              'can be', len(c.long_dir) > 100, len(c.long_dir))
        ed = Ed(c)
        ok, runs = ed.preview('document')
        check('a Preview with a name that is too long starts one viewer',
              ok and len(c.lines('start')) == 1 and runs == 1, c.lines())
        check('the control socket is in the folder of the user in /tmp, '
              'not in the folder that was given', len(c.socks()) == 1 and
              not os.listdir(c.long_dir), (c.socks(),
              os.listdir(c.long_dir)))
        st = os.lstat(fb)
        check('that folder is a directory of the user, mode 700',
              stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid() and
              stat.S_IMODE(st.st_mode) == 0o700, oct(st.st_mode))
        sp = os.path.join(fb, c.socks()[0]) if c.socks() else ''
        check('the socket is mode 600', sp != '' and
              stat.S_IMODE(os.stat(sp).st_mode) == 0o600, sp)
        check('the viewer shows the pages: it replied to the open',
              until(lambda: len(c.lines('replied')) + len(c.lines('ready'))
                    >= 1), c.lines())
        check('the viewer answers on that socket', sp != '' and
              request(sp, 'PING') is not None)
        ed.keys(['text:QQQ'])
        ed.until(lambda: 'QQQ' in ed.screen())
        ok, runs = ed.preview('document')
        check('a second Preview of the document goes to the same viewer',
              ok and len(c.lines('start')) == 1 and
              len(c.lines('open')) == 1 and len(c.socks()) == 1 and
              len(c.lines('replied')) == 1, c.lines())
        ed.close()
        check('the viewers of this run are ended through their sockets',
              quit_viewers(c), (c.socks(), c.lines()))
        check('and their sockets are gone, the folder is kept for others',
              c.socks() == [] and os.path.isdir(fb))

    # ---- the private directory must be safe --------------------------------
    c = Ctx()
    os.chmod(c.vdir, 0o777)
    ed = Ed(c)
    ed.keys(DOCUMENT)
    check('a directory for the sockets that others can write is refused '
          'with a message and no viewer is started',
          ed.until(lambda: 'is not private' in ed.screen()) and
          len(c.lines('start')) == 0, (ed.screen(), c.lines()))
    ed.close()
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    for d in short_dirs:
        shutil.rmtree(d, ignore_errors=True)

print('pvopen: %s' % ('all passed' if fails == 0 else '%d FAILURES' % fails))
sys.exit(1 if fails else 0)
