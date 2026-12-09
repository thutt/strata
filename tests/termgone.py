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

"""The Editor ends when its terminal is gone (worklist W143).

A program that has no controlling terminal (it runs in a sandbox or in a
session of its own) gets no SIGHUP when the other end of its pseudo-terminal
is closed, and every read of the keyboard fails at once.  The Editor used to
wait for a key in a loop that did not end, using a whole processor for as
long as it ran (a stred was found that had done so for two and a half
hours).  The tests start the Editor in a session of its own on a
pseudo-terminal, close the master, and require that the Editor ends within
a few seconds, by SIGHUP as it does when the signal comes, having used
little processor time; that it does so on the plain screen, with the menu
open and with a panel open; that a changed document is kept by the rule of
the Autosave (and left alone when the Autosave is off); and that one line
reaches the log of the run.  Run from the root of the source tree:

    STRED=BUILD/term/stred python3 -I -B tests/termgone.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, pty, re, select, shutil, signal, socket, struct, subprocess
import sys, tempfile, time, fcntl, termios

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostsys

here = os.path.dirname(os.path.abspath(__file__))
build = os.environ.get('STRATA_BUILD_DIR', '')
stred = os.environ.get('STRED', os.path.join(build, 'term', 'stred'))
fails = 0

# The seconds that the Editor may need to end, and that a screen may need to
# appear: a loaded machine is slow, so both are generous.
END_LIMIT = 20
SCREEN_LIMIT = 30
# The processor seconds that the Editor may use in all: the defect used one
# for each second of waiting.
CPU_LIMIT = 4.0

if not os.path.exists(stred):
    print('SKIP: build the programs first')
    sys.exit(0)


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


tmp = tempfile.mkdtemp(prefix='termgone.')
home = os.path.join(tmp, 'cfg')
os.makedirs(home)
original = os.path.join(here, 'data', 'print_panels.doc')


def run_text(path):
    """The text of a document, from stred --text."""
    out = os.path.join(tmp, 'text.txt')
    subprocess.run([stred, '--text', path, out], timeout=60,
                   capture_output=True)
    with open(out, errors='replace') as f:
        return f.read()


def read_log(sock):
    """The datagrams that arrived on the stand-in of the collector."""
    lines = []
    sock.setblocking(False)
    while True:
        try:
            lines.append(sock.recv(65536).decode('utf-8', 'replace'))
        except BlockingIOError:
            return lines


def scenario(name, steps, doc, extra_args=(), want_text=None,
             same_file=False):
    """Starts the Editor in a session of its own on a pseudo-terminal, does
    the steps (a pair of the bytes to send and the text to wait for), closes
    the master and judges how the Editor ended."""
    path = os.path.join(tmp, name + '.doc')
    shutil.copy(doc, path)
    before = open(path, 'rb').read()
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    sock_name = 'termgone-%d-%s' % (os.getpid(), name)
    log_name = hostsys.bind_log_socket(sock, sock_name)
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 25, 80, 0, 0))
    pid = os.fork()

    if pid == 0:
        # A session of its own: the terminal is not the controlling terminal
        # of the program, so closing the master sends it no signal.
        os.setsid()
        os.dup2(slave, 0)
        os.dup2(slave, 1)
        os.dup2(slave, 2)

        for fd in (master, slave):
            if fd > 2:
                os.close(fd)

        os.environ['TERM'] = 'xterm'
        os.environ['STRATA_HOME'] = home
        os.environ['STRATA_ASCII'] = '0'
        os.environ['STRATA_COLORS'] = 'none'
        os.environ['STRATA_LOG_SOCKET'] = log_name
        os.execv(stred, [stred] + list(extra_args) + [path])

    os.close(slave)
    buf = b''

    def wait_for(text):
        nonlocal buf
        end = time.time() + SCREEN_LIMIT

        while time.time() < end:
            if text.encode() in buf:
                return True

            r, _, _ = select.select([master], [], [], 0.1)

            if r:
                try:
                    buf += os.read(master, 65536)
                except OSError:
                    return False

        return False

    shown = wait_for('F12: Menu')
    ok_steps = shown

    for send, text in steps:
        if not ok_steps:
            break

        buf = b''
        os.write(master, send)
        ok_steps = wait_for(text)

    check('%s: the screen was there before the terminal was closed'
          % name, ok_steps, re.sub(rb'\x1b\[[0-9;?]*[A-Za-z]', b' ',
                                   buf)[-200:])
    os.close(master)
    t0 = time.time()
    status = None
    usage = None

    while time.time() - t0 < END_LIMIT:
        done, status, usage = os.wait4(pid, os.WNOHANG)

        if done != 0:
            break

        time.sleep(0.1)
    else:
        os.kill(pid, signal.SIGKILL)
        os.wait4(pid, 0)
        check('%s: the Editor ends within %d seconds' % (name, END_LIMIT),
              False, 'still running; stopped by its PID')
        return None

    took = time.time() - t0
    check('%s: the Editor ended within %d seconds (%.1f)'
          % (name, END_LIMIT, took), took < END_LIMIT)
    check('%s: it ended by SIGHUP, as it does when the signal comes'
          % name, os.WIFSIGNALED(status) and os.WTERMSIG(status) ==
          signal.SIGHUP, status)
    cpu = usage.ru_utime + usage.ru_stime
    check('%s: it used little processor time (%.2f seconds)' % (name, cpu),
          cpu < CPU_LIMIT, cpu)
    lines = read_log(sock)
    sock.close()
    check('%s: the log of the run has one line that names the lost terminal'
          % name, any('the terminal of process' in l and 'is gone' in l
                      for l in lines), lines)

    if want_text is not None:
        check('%s: the changed document was kept (Autosave on)' % name,
              want_text in run_text(path), run_text(path)[:200])
        check('%s: the log of the run names the document that was kept'
              % name, any('was saved by the Autosave' in l and path in l
                          for l in lines), lines)

    if same_file:
        after = open(path, 'rb').read()
        check('%s: the document is as it was (Autosave off)' % name,
              after == before)

    return lines


F12 = b'\x1b[24~'
F9 = b'\x1b[20~'

scenario('plain', [], original)
scenario('menu', [(F12, 'Global')], original)
scenario('panel', [(F9, 'Search for')], original)
scenario('changed', [(b'ZQXJ', 'ZQXJ')], original, want_text='ZQXJ')
scenario('autosaveoff', [(b'ZQXJ', 'ZQXJ')], original,
         extra_args=('--autosave', 'no'), same_file=True)

shutil.rmtree(tmp, ignore_errors=True)
print('termgone: all passed' if fails == 0 else 'termgone: %d FAILURES'
      % fails)
sys.exit(1 if fails else 0)
