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

"""The control channel of the Viewer (docs/PREVIEW-OPEN.txt, section 3): the
real dviview runs under Xvfb on a DVI file and the test speaks the protocol
on its socket.  Nothing here waits for a time: each step waits for a title of
the window, an answer or the end of a process, with a limit.
"""
import sys as _s; _s.dont_write_bytecode = True
import os, shutil, signal, socket, stat, subprocess, sys, tempfile, time

here = os.path.dirname(os.path.abspath(__file__))
bdir = os.environ.get('STRATA_BUILD_DIR', '')
dviview = os.environ.get('DVIVIEW', os.path.join(bdir, 'term', 'dviview'))
LIMIT = 30

for tool in ('Xvfb', 'xdotool', 'latex'):
    if shutil.which(tool) is None:
        print('SKIP: %s is not installed' % tool)
        sys.exit(0)
if not os.path.exists(dviview):
    print('SKIP: dviview is not built')
    sys.exit(0)

fails = 0
tmp = tempfile.mkdtemp(prefix='pvc')


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def until(fn, limit=LIMIT):
    """The value of fn once it is true, or the last value after the limit."""
    end = time.time() + limit
    v = fn()
    while not v and time.time() < end:
        time.sleep(0.05)
        v = fn()
    return v


def make_dvi(name, pages):
    """A DVI file of the given number of pages, in a directory strpv.NAME."""
    d = os.path.join(tmp, 'strpv.' + name)
    os.makedirs(d)
    src = os.path.join(d, 'preview.tex')
    with open(src, 'w') as f:
        f.write('\\documentclass{article}\\begin{document}\n')
        for i in range(pages):
            f.write('Page %d of %s.\\newpage\n' % (i + 1, name))
        f.write('\\end{document}\n')
    r = subprocess.run(['latex', '-interaction=batchmode', '-halt-on-error',
        'preview.tex'], cwd=d, capture_output=True, timeout=600)
    if r.returncode != 0 or not os.path.exists(os.path.join(d, 'preview.dvi')):
        print('SKIP: latex made no DVI file: %s' % r.stdout[-200:])
        sys.exit(0)
    return d


def request(sock, line, limit=10):
    """One request; the reply line, or None when nothing answered."""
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


dfd_r, dfd_w = os.pipe()
xerr = tempfile.TemporaryFile()
xvfb = subprocess.Popen(['Xvfb', '-noreset', '-displayfd', str(dfd_w),
        '-screen', '0',
    '1000x800x24'], stdout=subprocess.DEVNULL, stderr=xerr,
    pass_fds=(dfd_w,))
os.close(dfd_w)
num = b''
while not num.endswith(b'\n'):
    chunk = os.read(dfd_r, 16)
    if not chunk:
        print('SKIP: Xvfb does not start')
        sys.exit(0)
    num += chunk
os.close(dfd_r)
disp = ':' + num.decode().strip()
env = dict(os.environ, DISPLAY=disp, DVIVIEW_PLAIN='1')
# The socket folder is under a SHORT path, whatever TMPDIR is: the name of a
# socket must fit an address (about 107 characters).  mkdtemp makes it mode
# 0700 and it is removed at the end.
vdir = tempfile.mkdtemp(prefix='pv', dir='/tmp')
sock = os.path.join(vdir, 'vtest.sock')


def title(win):
    return subprocess.run(['xdotool', 'getwindowname', win], env=env,
        capture_output=True, text=True, timeout=600).stdout.strip()


def find_window():
    out = subprocess.run(['xdotool', 'search', '--name', 'preview.dvi'],
        env=env, capture_output=True, text=True, timeout=600).stdout.split()
    return out[-1] if out else ''


def key(win, k):
    subprocess.run(['xdotool', 'key', '--window', win, k], env=env,
        capture_output=True, timeout=600)


def start(dvi_dir, own=True, report=None):
    """A viewer on the file; returns (process, ready) after it said R."""
    rfd, wfd = os.pipe()
    report = report or os.path.join(dvi_dir, 'viewer.txt')
    args = [dviview, os.path.join(dvi_dir, 'preview.dvi'), '--report', report,
        '--control', sock, '--ready-fd', str(wfd)]
    if own:
        args += ['--own', dvi_dir]
    errname = os.path.join(dvi_dir, 'viewer.err')
    with open(errname, 'w') as errf:
        p = subprocess.Popen(args, env=env, stdout=subprocess.DEVNULL,
            stderr=errf, pass_fds=(wfd,))
    p.err_path = errname
    os.close(wfd)
    got = b''
    end = time.time() + LIMIT
    while time.time() < end and not got.endswith(b'\n'):
        import select
        r, _, _ = select.select([rfd], [], [], 0.2)
        if r:
            chunk = os.read(rfd, 8)
            if not chunk:
                break
            got += chunk
        elif p.poll() is not None:
            break
    os.close(rfd)
    return p, got == b'R\n'


def why(p):
    """What to show when a viewer did not start: whether it is running, its
    exit status, what it wrote to the error output, and the window names."""
    try:
        with open(p.err_path) as f:
            written = f.read()[-600:]
    except OSError:
        written = '(no error file)'

    xerr.seek(0)
    xwritten = xerr.read().decode(errors='replace')[-400:]

    return 'status %s, error output: %s; Xvfb status %s, error output: %s' % (
        p.poll(), written, xvfb.poll(), xwritten)


def wait_title(win, part):
    return until(lambda: part in title(win))


try:
    a = make_dvi('a', 3)
    b = make_dvi('b', 5)
    c = make_dvi('c', 1)
    bad = os.path.join(tmp, 'notdvi.dvi')
    with open(bad, 'w') as f:
        f.write('this is not a DVI file\n')

    p, ready = start(a)
    check('the viewer says R once its window is open and it listens', ready,
          why(p))
    win = until(find_window)
    check('the window is open and shows page 1 of 3',
          bool(win) and wait_title(win, 'page 1/3'), title(win) if win else '')
    st = os.stat(sock) if os.path.exists(sock) else None
    check('the socket is there, mode 0600, and only the owner can use it',
          st is not None and stat.S_ISSOCK(st.st_mode) and
          stat.S_IMODE(st.st_mode) == 0o600,
          oct(st.st_mode) if st else 'no socket')

    r = request(sock, 'PING')
    check('PING is answered with OK and the process id of the viewer',
          r == 'OK %d' % p.pid, r)

    key(win, 'n')
    check('the person turns to page 2', wait_title(win, 'page 2/3'),
          title(win))
    key(win, 'plus')
    check('the person zooms in', wait_title(win, '125%'), title(win))

    # A second viewer on the same socket does not take it over.
    p2, ready2 = start(c, own=False)
    rc2 = None
    try:
        rc2 = p2.wait(timeout=LIMIT)
    except subprocess.TimeoutExpired:
        p2.kill()
        p2.wait(timeout=60)
    check('a second viewer on the same socket ends with an error and does '
          'not say R', rc2 not in (None, 0) and not ready2, (rc2, ready2))
    check('the first viewer still answers', request(sock, 'PING') ==
          'OK %d' % p.pid)

    r = request(sock, 'OPEN\t%s\t%s\t%s' % (os.path.join(b, 'preview.dvi'),
        b, os.path.join(b, 'viewer.txt')))
    check('OPEN shows the pages of another file: OK, 5 pages, the page that '
          'was shown (2)', r == 'OK 5 2', r)
    check('the title shows page 2 of 5 and the zoom is kept',
          wait_title(win, 'page 2/5') and '125%' in title(win), title(win))
    check('the directory of the old pages is removed, that of the new ones '
          'stays', until(lambda: not os.path.exists(a)) and
          os.path.isdir(b), (os.path.exists(a), os.path.exists(b)))

    r = request(sock, 'OPEN\t%s\t%s\t%s' % (os.path.join(c, 'preview.dvi'),
        c, os.path.join(c, 'viewer.txt')))
    check('OPEN of a file with fewer pages shows its last page: OK 1 1',
          r == 'OK 1 1', r)
    check('the title shows page 1 of 1', wait_title(win, 'page 1/1'),
          title(win))

    r = request(sock, 'STALE')
    check('STALE is answered OK', r == 'OK', r)
    check('the title says OUT OF DATE', wait_title(win, 'OUT OF DATE'),
          title(win))
    r = request(sock, 'FRESH')
    check('FRESH is answered OK and takes the mark away',
          r == 'OK' and until(lambda: 'OUT OF DATE' not in title(win)),
          (r, title(win)))
    request(sock, 'STALE')
    wait_title(win, 'OUT OF DATE')
    f = make_dvi('f', 4)
    request(sock, 'OPEN\t%s\t%s\t%s' % (os.path.join(f, 'preview.dvi'),
        f, os.path.join(f, 'viewer.txt')))
    check('an OPEN takes the mark away too',
          until(lambda: 'OUT OF DATE' not in title(win)), title(win))

    before = title(win)
    r = request(sock, 'OPEN\t%s\t-\t' % bad)
    check('OPEN of a file that is no DVI file is refused with ERR',
          r is not None and r.startswith('ERR'), r)
    check('the old pages stay shown', title(win) == before and
          os.path.isdir(f), (title(win), before))
    r = request(sock, 'OPEN\trelative.dvi\t-\t')
    check('OPEN with a path that is not absolute is refused with ERR',
          r is not None and r.startswith('ERR'), r)
    r = request(sock, 'NONSENSE')
    check('an unknown request is refused with ERR',
          r is not None and r.startswith('ERR'), r)
    # A connection that sends no line gets the refusal after a second.
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(LIMIT)
    s.connect(sock)
    data = s.recv(200)
    s.close()
    check('a connection that sends nothing is refused after a while',
          data.startswith(b'ERR'), data)
    check('the viewer is still alive after the bad requests',
          request(sock, 'PING') == 'OK %d' % p.pid)

    key(win, 'q')
    try:
        rc = p.wait(timeout=LIMIT)
    except subprocess.TimeoutExpired:
        p.kill()
        rc = p.wait(timeout=60)
    check('the person closes the viewer: it ends with status 0', rc == 0, rc)
    check('the socket file is gone', not os.path.exists(sock))
    check('the directory that the viewer owned is gone',
          not os.path.exists(b), os.listdir(tmp))

    # A viewer that was killed leaves its socket file: a new one replaces it.
    d = make_dvi('d', 2)
    p, ready = start(d)
    until(find_window)
    p.kill()
    p.wait(timeout=60)
    check('a viewer that was killed left its socket file',
          os.path.exists(sock))
    e = make_dvi('e', 2)
    p, ready = start(e)
    check('a new viewer takes the place of the dead one and says R', ready)
    check('and it answers on the same socket', request(sock, 'PING') ==
          'OK %d' % p.pid)
    p.terminate()
    try:
        rc = p.wait(timeout=LIMIT)
    except subprocess.TimeoutExpired:
        p.kill()
        rc = p.wait(timeout=60)
    check('SIGTERM ends the viewer, removes its socket and its directory',
          not os.path.exists(sock) and not os.path.exists(e),
          (os.path.exists(sock), os.path.exists(e)))
finally:
    xvfb.terminate()
    try:
        xvfb.wait(timeout=60)
    except subprocess.TimeoutExpired:
        xvfb.kill()
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(vdir, ignore_errors=True)

print('pvctl: %s' % ('all passed' if fails == 0 else '%d FAILURES' % fails))
sys.exit(1 if fails else 0)
