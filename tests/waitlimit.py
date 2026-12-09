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

"""The tests do not wait without a limit (docs/TEST-TIMEOUTS.txt).

A test that waits for something that never comes must fail with a message
and not stand still for hours: a smoke run once stood still from 18:14 on,
because tests/errlog.py waited for a preview that LaTeX could not make (a
LaTeX file was not installed) and its wait had no limit.  The checks:

  runlimit.py ends a script that never ends, with a FAIL line and status 1,
  and also the programs that the script started; it passes the status and
  the output of a script that ends.
  reap (tests/waitbound.py) ends a child that ignores SIGTERM.
  smokerun.py ends a script that runs over SMOKE_LIMIT with a FAIL line.
  A machine that has pdflatex and not pmboxdraw.sty fails errlog.py at once
  with the name of the file and of its package (a kpsewhich that hides the
  file stands in for the machine).
  The source of every test is scanned: no wait for a process, a
  communication or a program run without a timeout, no blocking waitpid, no
  input(); and every test script of the Makefile is run through runlimit.py.
  The scanner is tried on a source that has each of these faults.

    python3 -I -B tests/waitlimit.py
"""
import sys as _s; _s.dont_write_bytecode = True
import ast
import glob
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostsys

with open(hostsys.PREREQS) as _f:
    tex_package = [ln.split('|')[2] for ln in _f
                   if ln.startswith('tex|pmboxdraw.sty|')][0]
import time

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
sys.path.insert(0, here)
import waitbound

fails = 0
SUB = ('run', 'call', 'check_call', 'check_output')


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def faults(source):
    """The waits without a limit in the Python source: a list of
    (line, what)."""
    found = []

    for n in ast.walk(ast.parse(source)):
        if not isinstance(n, ast.Call):
            continue

        fn = n.func
        kw = [k.arg for k in n.keywords]
        name = ''
        base = ''

        if isinstance(fn, ast.Attribute):
            name = fn.attr

            if isinstance(fn.value, ast.Name):
                base = fn.value.id
        elif isinstance(fn, ast.Name):
            name = fn.id

        if base == 'subprocess' and name in SUB and 'timeout' not in kw:
            found.append((n.lineno, 'subprocess.%s has no timeout' % name))
        elif name == 'communicate' and 'timeout' not in kw:
            found.append((n.lineno, 'communicate has no timeout'))
        elif name == 'wait' and len(n.args) == 0 and 'timeout' not in kw:
            found.append((n.lineno, 'wait has no timeout'))
        elif name == 'waitpid' and len(n.args) == 2 and \
                isinstance(n.args[1], ast.Constant) and n.args[1].value == 0:
            found.append((n.lineno, 'waitpid blocks'))
        elif name == 'input' and base == '':
            found.append((n.lineno, 'input() waits for a person'))

    return found


tmp = tempfile.mkdtemp(prefix='wl')


def script(name, text):
    path = os.path.join(tmp, name)
    with open(path, 'w') as f:
        f.write(text)
    return path


def run(args, env=None, limit=60):
    """Run a program with a limit: (status or None, output, seconds).  A
    program that runs over the limit is killed with its session."""
    t0 = time.time()
    p = subprocess.Popen(args, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, env=env,
        start_new_session=True)
    try:
        out, _ = p.communicate(timeout=limit)
        return p.returncode, out, time.time() - t0
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, _ = p.communicate(timeout=30)
        return None, out, time.time() - t0


def gone(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return True
    return False


try:
    # ---- runlimit.py ---------------------------------------------------
    rl = os.path.join(here, 'runlimit.py')
    pidfile = os.path.join(tmp, 'child.pid')
    sleeper = script('sleeper.py',
        'import os, subprocess, sys, time\n'
        'c = subprocess.Popen([sys.executable, "-c", "import time; '
        'time.sleep(600)"])\n'
        'open(%r, "w").write(str(c.pid))\n'
        'print("ok started", flush=True)\n'
        'time.sleep(600)\n' % pidfile)
    rc, out, secs = run([sys.executable, '-I', '-B', rl, '--limit', '2',
                         sleeper], limit=60)

    check('runlimit: a script that never ends is stopped, status 1',
          rc == 1 and secs < 30, (rc, secs, out))
    check('runlimit: the line says FAIL, the script and TIMEOUT',
          re.search(r'^FAIL .*sleeper\.py: TIMEOUT after 2 seconds', out,
                    re.M) is not None, out)
    check('runlimit: the output before the stop is passed on',
          'ok started' in out, out)
    time.sleep(0.5)
    kid = int(open(pidfile).read())
    check('runlimit: the program that the script started is ended too',
          gone(kid), kid)

    fine = script('fine.py', 'print("ok fine")\nraise SystemExit(3)\n')
    rc, out, secs = run([sys.executable, '-I', '-B', rl, '--limit', '20',
                         fine])
    check('runlimit: the status and the output of a script that ends are '
          'passed on', rc == 3 and 'ok fine' in out, (rc, out))

    env = dict(os.environ, TEST_LIMIT='2')
    rc, out, secs = run([sys.executable, '-I', '-B', rl, sleeper], env=env)
    check('runlimit: the variable TEST_LIMIT sets the limit',
          rc == 1 and 'TIMEOUT after 2 seconds' in out, (rc, out))
    time.sleep(0.2)
    try:
        os.kill(int(open(pidfile).read()), signal.SIGKILL)
    except OSError:
        pass

    # ---- reap ---------------------------------------------------------
    pid = os.fork()
    if pid == 0:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        time.sleep(600)
        os._exit(0)
    time.sleep(0.3)
    os.kill(pid, signal.SIGTERM)
    t0 = time.time()
    st = waitbound.reap(pid, 1)
    check('reap: a child that ignores SIGTERM is killed after the limit',
          st is not None and os.WIFSIGNALED(st) and
          os.WTERMSIG(st) == signal.SIGKILL and time.time() - t0 < 12,
          (st, time.time() - t0))

    # ---- smokerun.py ----------------------------------------------------
    import smokerun
    smokerun.here = tmp
    script('napper.py', 'import time\ntime.sleep(15)\n')
    results = {}
    os.environ['SMOKE_LIMIT'] = '2'
    srun = os.path.join(tmp, 'srun')
    os.mkdir(srun)
    t0 = time.time()
    smokerun.run_one('napper.py', srun, 0, results)
    r = results['napper.py']
    check('smokerun: a script over SMOKE_LIMIT is stopped and fails',
          r['rc'] == 1 and time.time() - t0 < 12 and
          'FAIL napper.py: TIMEOUT after 2 seconds' in r['text'], r)
    results = {}
    smokerun.run_one('napper.py', srun, 2, results)
    r = results['napper.py']
    check('smokerun: with --quick the stop is no failure', r['rc'] == 0 and
          r['cut'], r)
    os.environ.pop('SMOKE_LIMIT')
    try:
        os.kill(int(open(pidfile).read()), signal.SIGKILL)
    except OSError:
        pass

    # ---- a machine without a file that the Printer needs ---------------
    real = shutil.which('kpsewhich')
    if shutil.which('pdflatex') and real:
        stub = os.path.join(tmp, 'stub')
        os.mkdir(stub)
        kps = os.path.join(stub, 'kpsewhich')
        with open(kps, 'w') as f:
            f.write('#!/bin/sh\nif [ "$1" = pmboxdraw.sty ]; then exit 0; '
                    'fi\nexec %s "$@"\n' % real)
        os.chmod(kps, 0o755)
        env = dict(os.environ, PATH=stub + ':' + os.environ['PATH'])
        rc, out, secs = run([sys.executable, '-I', '-B',
            os.path.join(here, 'errlog.py')], env=env, limit=100)
        check('errlog.py fails at once when pmboxdraw.sty is missing',
              rc == 1 and secs < 60, (rc, secs, out[-300:]))
        check('the FAIL names the file and its package',
              'FAIL LaTeX is installed but the Printer needs files' in out
              and 'pmboxdraw.sty (package %s)' % tex_package in out, out)
    else:
        print('SKIP: pdflatex or kpsewhich is not installed')

    # ---- the scanner, tried on faults -----------------------------------
    bad = {
        'subprocess.run': 'import subprocess\nsubprocess.run(["x"])\n',
        'subprocess.check_output':
            'import subprocess\nsubprocess.check_output(["x"])\n',
        'communicate': 'p.communicate()\n',
        'wait': 'p.wait()\n',
        'waitpid': 'import os\nos.waitpid(1, 0)\n',
        'input': 'input()\n',
    }
    for what, src in sorted(bad.items()):
        check('the scanner finds %s without a limit' % what,
              len(faults(src)) == 1, faults(src))
    good = ('import os, subprocess\n'
            'subprocess.run(["x"], timeout=5)\n'
            'p.communicate(timeout=5)\np.wait(timeout=5)\n'
            'os.waitpid(1, os.WNOHANG)\n')
    check('the scanner passes waits that have a limit', faults(good) == [],
          faults(good))

    # ---- the tests of this tree ------------------------------------------
    sources = sorted(glob.glob(os.path.join(here, '*.py')))
    allfaults = []
    for path in sources:
        with open(path) as f:
            for line, what in faults(f.read()):
                allfaults.append('%s:%d %s' % (os.path.basename(path), line,
                                               what))
    check('no test waits without a limit (%d tests scanned)' % len(sources),
          allfaults == [], '\n'.join(allfaults[:20]))

    with open(os.path.join(root, 'Makefile')) as f:
        make = f.read()
    direct = [l for l in make.split('\n')
              if re.search(r'python3 -I (-B )?tests/(?!runlimit)', l)]
    check('every test script of the Makefile runs through runlimit.py',
          direct == [], direct[:5])
    check('the Makefile names the command of the tests',
          'PYT      = python3 -I -B tests/runlimit.py' in make)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('waitlimit: %d failures' % fails)
sys.exit(1 if fails else 0)
