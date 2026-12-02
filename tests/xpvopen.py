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

"""Preview that stays open in the X11 Editor (docs/PREVIEW-OPEN.txt).  The X11
Editor, the real Printer and the real Viewer run under Xvfb.  After a Preview
the Editor takes keys while the Viewer is open, a second Preview shows the new
pages in the same Viewer (one Viewer process, the directory of the old pages
is gone), the Viewer that the person closed is started again by the next
Preview, and no file is left when the Viewers are closed.  Each step waits
for a window, a line of the screen or a process, with a limit; none waits for
a time.
"""
import sys as _s; _s.dont_write_bytecode = True
import os, re, shutil, signal, socket, subprocess, sys, tempfile, time
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bindir = os.environ.get('XBIN', os.path.join(os.environ.get('STRATA_BUILD_DIR',
    ''), 'x11'))
sample = os.environ.get('DOCSRC', os.path.join(root, 'tests', 'samples'))
helpf = os.environ.get('STRATA_HELP', os.path.join(
    os.environ.get('STRATA_BUILD_DIR', ''), 'strata.hlp'))
LIMIT = 120
for tool in ('Xvfb', 'xdotool', 'xkbcomp', 'latex'):
    if not shutil.which(tool):
        print('SKIP: %s not installed' % tool)
        sys.exit(0)
for prog in ('stred', 'strprint', 'dviview'):
    if not os.path.exists(os.path.join(bindir, prog)):
        print('SKIP: run `make x11 dviview` first (%s)' % prog)
        sys.exit(0)

dfd_r, dfd_w = os.pipe()
xvfb = subprocess.Popen(['Xvfb', '-noreset', '-displayfd', str(dfd_w),
    '-screen', '0', '1280x800x24'], stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL, pass_fds=(dfd_w,))
os.close(dfd_w)
num = b''
while not num.endswith(b'\n'):
    chunk = os.read(dfd_r, 16)
    if not chunk:
        print('FAIL: Xvfb did not start')
        sys.exit(1)
    num += chunk
os.close(dfd_r)
disp = ':' + num.decode().strip()


def one_level_function_keys(display):
    """Give F1 to F12 one level, as the other X11 tests do (see
    tests/xcommentkeys.py): else xdotool sends Alt with them."""
    km = subprocess.run(['xkbcomp', '-xkb', display, '-'],
        capture_output=True, text=True, timeout=600).stdout
    km = re.sub(r'(key <FK\d\d> \{\s*)type= "CTRL\+ALT",\s*'
        r'symbols\[Group1\]= \[\s*(F\d+),[^\]]*\]',
        r'\1type= "ONE_LEVEL", symbols[Group1]= [ \2 ]', km)
    subprocess.run(['xkbcomp', '-w0', '-', display], input=km, text=True,
        capture_output=True, timeout=600)


one_level_function_keys(disp)
tmp = tempfile.mkdtemp(prefix='xpo')
dump = os.path.join(tmp, 'dump')
tdir = os.path.join(tmp, 'tmp')
# The socket folder is under a SHORT path, whatever TMPDIR is: the name of a
# socket must fit an address (about 107 characters), and the Editor takes
# another folder for a name that does not fit.  mkdtemp makes it mode 0700 and
# it is removed at the end.
vdir = tempfile.mkdtemp(prefix='xv', dir='/tmp')
os.makedirs(tdir)
shadowbin = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         'shadowbin')
env = dict(os.environ, DISPLAY=disp, STRATA_X11_DUMP=dump, TMPDIR=tdir,
    STRATA_VIEW_DIR=vdir, DVIVIEW_PLAIN='1',
    PATH=shadowbin + ':' + os.environ.get('PATH', ''),
    XDG_CONFIG_HOME=os.path.join(tmp, 'cfg'),
    STRATA_HOME=os.path.join(tmp, 'strata-home'), SHELL='/bin/true')
for k in ('STRATA_STRPRINT', 'STRATA_DVIVIEW', 'XDG_RUNTIME_DIR'):
    env.pop(k, None)
# No background run changes the pages that this test counts.
env['STRATA_NO_AUTOPREVIEW'] = '1'
fails = 0
procs = []


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def xdo(*a):
    return subprocess.run(['xdotool'] + list(a), env=env, capture_output=True,
        text=True, timeout=600).stdout.strip()


def screen():
    try:
        return open(dump, encoding='utf-8').read()
    except OSError:
        return ''


def until(pred, t=LIMIT):
    end = time.time() + t
    v = pred()
    while not v and time.time() < end:
        time.sleep(0.1)
        v = pred()
    return v


def editor_window():
    out = xdo('search', '--name', '^stred$')
    return out.split()[0] if out else ''


def viewer_windows():
    out = xdo('search', '--name', 'preview.dvi')
    return out.split() if out else []


def key(w, *keys):
    subprocess.run(['xdotool', 'key', '--window', w, '--delay', '70'] +
        list(keys), env=env, capture_output=True, timeout=600)


def typ(w, s):
    subprocess.run(['xdotool', 'type', '--window', w, '--delay', '40', s],
        env=env, capture_output=True, timeout=600)


def viewer_pids():
    """The processes of dviview that show a file in our private TMPDIR."""
    out = subprocess.run(['ps', '-eo', 'pid,args'], capture_output=True,
        text=True, timeout=600).stdout
    pids = []
    for line in out.splitlines():
        if '/dviview' in line and tdir in line and '--control' in line:
            pids.append(int(line.split()[0]))
    return pids


def strpv():
    return sorted(n for n in os.listdir(tdir) if n.startswith('strpv.'))


def socks():
    return sorted(n for n in os.listdir(vdir) if n.endswith('.sock'))


def title(w):
    return xdo('getwindowname', w)


def preview(w):
    key(w, 'F12')
    key(w, 'p', 'p')
    key(w, 'Return')
    key(w, 'Insert')


try:
    doc = os.path.join(tmp, 'work.doc')
    shutil.copy(os.path.join(sample, 'plan-title-table.doc'), doc)
    if os.path.exists(dump):
        os.remove(dump)
    ed = subprocess.Popen([os.path.join(bindir, 'stred'), '-H', helpf, doc],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    procs.append(ed)
    until(lambda: len(screen()) > 0)
    w = until(editor_window)
    check('x11: the Editor shows the document', bool(w) and len(screen()) > 0)

    preview(w)
    vw = until(lambda: viewer_windows())
    check('x11: the first Preview opens a Viewer window', bool(vw),
          screen())
    check('x11: one Viewer process, one control socket',
          len(viewer_pids()) == 1 and len(socks()) == 1,
          (viewer_pids(), socks()))
    first_dirs = strpv()
    typ(w, 'QQQ')
    check('x11: the Editor takes keys while the Viewer is open',
          until(lambda: 'QQQ' in screen(), 30), screen())
    pid1 = viewer_pids()[0] if viewer_pids() else 0
    check('x11: the first change after the preview is told to the Viewer: '
          'the title says OUT OF DATE',
          bool(vw) and until(lambda: 'OUT OF DATE' in title(vw[-1]), 30),
          title(vw[-1]) if vw else '')

    preview(w)
    check('x11: a second Preview shows the new pages in the same Viewer: '
          'the directory of the old pages is gone and one new one stays',
          until(lambda: len(strpv()) == 1 and strpv() != first_dirs),
          (first_dirs, strpv()))
    check('x11: still one Viewer process, the same one',
          viewer_pids() == [pid1], (pid1, viewer_pids()))
    check('x11: the mark OUT OF DATE is gone after the new pages',
          bool(vw) and until(lambda: 'OUT OF DATE' not in title(vw[-1])),
          title(vw[-1]) if vw else '')
    typ(w, 'RRR')
    check('x11: the Editor goes on', until(lambda: 'RRR' in screen(), 30),
          screen())

    # The person closes the Viewer: the next Preview starts a new one.
    key(vw[-1], 'q')
    check('x11: closing the Viewer ends its process and removes its socket '
          'and its directory', until(lambda: viewer_pids() == [] and
          socks() == [] and strpv() == []),
          (viewer_pids(), socks(), strpv()))
    preview(w)
    nvw = until(lambda: viewer_windows())
    check('x11: the next Preview starts a new Viewer', bool(nvw) and
          len(viewer_pids()) == 1, (nvw, viewer_pids()))

    # The Editor ends; the Viewer stays until its window is closed.
    pid2 = viewer_pids()[0] if viewer_pids() else 0
    ed.terminate()
    try:
        ed.wait(timeout=LIMIT)
    except subprocess.TimeoutExpired:
        ed.kill()
        ed.wait(timeout=60)
    check('x11: the Viewer is still there after the Editor ended',
          viewer_pids() == [pid2] and len(socks()) == 1,
          (pid2, viewer_pids(), socks()))
    vw2 = viewer_windows()
    if vw2:
        key(vw2[-1], 'q')
    check('x11: nothing is left when the Viewer is closed',
          until(lambda: viewer_pids() == [] and socks() == [] and
                strpv() == []),
          (viewer_pids(), socks(), os.listdir(tdir)))
finally:
    for p in procs:
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=60)
            except subprocess.TimeoutExpired:
                p.kill()
    for pid in viewer_pids():
        os.kill(pid, signal.SIGTERM)
    xvfb.terminate()
    try:
        xvfb.wait(timeout=60)
    except subprocess.TimeoutExpired:
        xvfb.kill()
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(vdir, ignore_errors=True)

print('xpvopen: %s' % ('all passed' if fails == 0 else '%d FAILURES' % fails))
sys.exit(1 if fails else 0)
