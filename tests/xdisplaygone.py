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

"""The Editor in a window ends when its display is gone (worklist W143).

The X server of the window is stopped (by its PID: it is the Xvfb that this
test started).  The Editor must end within a few seconds, with the status 1,
having used little processor time; a changed document is kept by the rule of
the Autosave; and one line reaches the log of the run.  Run from the root of
the source tree:

    XBIN=BUILD/x11 python3 -I -B tests/xdisplaygone.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, shutil, signal, socket, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostsys
bindir = os.environ.get('XBIN', os.path.join(os.environ.get('STRATA_BUILD_DIR',
    ''), 'x11'))
here = os.path.dirname(os.path.abspath(__file__))
for tool in ('Xvfb', 'xdotool'):
    if not shutil.which(tool):
        print('SKIP: %s not installed' % tool)
        sys.exit(0)
stred = os.path.join(bindir, 'stred')
if not os.path.exists(stred):
    print('SKIP: run `make x11` first')
    sys.exit(0)

END_LIMIT = 20
CPU_LIMIT = 4.0
fails = 0


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


dfd_r, dfd_w = os.pipe()
xvfb = subprocess.Popen(['Xvfb', '-noreset', '-displayfd', str(dfd_w),
    '-screen', '0', '1024x768x24'], stdout=subprocess.DEVNULL,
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
tmp = tempfile.mkdtemp(prefix='xdisplaygone.')
doc = os.path.join(tmp, 'g.doc')
shutil.copy(os.path.join(here, 'data', 'print_panels.doc'), doc)
sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
sock_name = 'xdisplaygone-%d' % os.getpid()
log_name = hostsys.bind_log_socket(sock, sock_name)
env = dict(os.environ, DISPLAY=disp, STRATA_HOME=os.path.join(tmp, 'home'),
    XDG_CONFIG_HOME=os.path.join(tmp, 'cfg'),
    XDG_CACHE_HOME=os.path.join(tmp, 'cache'), SHELL='/bin/true',
    STRATA_LOG_SOCKET=log_name)
p = subprocess.Popen([stred, doc], env=env, stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL)
win = None
for _ in range(300):
    win = subprocess.run(['xdotool', 'search', '--name', '^stred$'], env=env,
        capture_output=True, text=True, timeout=600).stdout.split()
    if win:
        break
    time.sleep(0.1)
check('the window of the Editor is there', win != [] and win is not None)
time.sleep(1.5)
if win:
    subprocess.run(['xdotool', 'key', '--window', win[0], 'z', 'q', 'x', 'j'],
        env=env, timeout=600, capture_output=True)
time.sleep(1.0)
xvfb.send_signal(signal.SIGTERM)
xvfb.wait(timeout=60)
t0 = time.time()
status = None
usage = None

while time.time() - t0 < END_LIMIT:
    done, status, usage = os.wait4(p.pid, os.WNOHANG)

    if done != 0:
        break

    time.sleep(0.1)
else:
    p.kill()
    p.wait(timeout=60)
    check('the Editor ends within %d seconds' % END_LIMIT, False,
          'still running; stopped by its PID')

if usage is not None:
    took = time.time() - t0
    check('the Editor ended within %d seconds (%.1f)' % (END_LIMIT, took),
          True)
    check('it ended with the status 1', os.WIFEXITED(status) and
          os.WEXITSTATUS(status) == 1, status)
    cpu = usage.ru_utime + usage.ru_stime
    check('it used little processor time (%.2f seconds)' % cpu,
          cpu < CPU_LIMIT, cpu)

lines = []
sock.setblocking(False)
while True:
    try:
        lines.append(sock.recv(65536).decode('utf-8', 'replace'))
    except BlockingIOError:
        break
check('the log of the run has one line that names the lost display',
      any('connection to the display' in l and 'is lost' in l
          for l in lines), lines)
check('the log of the run names the document that was kept',
      any('was saved by the Autosave' in l and doc in l for l in lines),
      lines)
out = os.path.join(tmp, 'text.txt')
subprocess.run([stred, '--text', doc, out], env=env, timeout=60,
               capture_output=True)
check('the changed document was kept (Autosave on)',
      'zqxj' in open(out, errors='replace').read().lower())
shutil.rmtree(tmp, ignore_errors=True)
print('xdisplaygone: all passed' if fails == 0 else
      'xdisplaygone: %d FAILURES' % fails)
sys.exit(1 if fails else 0)
