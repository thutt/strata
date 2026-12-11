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

"""The asan build type asks the system what it needs before it is set up:
platform_asan_check of scripts/platform/NAME.sh prints what is missing and
returns 1, or prints nothing and returns 0, and scripts/setup refuses the
build type when it returns 1.

    python3 -I -B tests/asancheck.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os
import subprocess
import sys
import tempfile

project = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
scripts = os.path.join(project, 'scripts')
LIMIT = 60
fails = 0


def check(name, ok, detail=''):
    global fails
    if ok:
        print('ok   %s' % name)
    else:
        fails += 1
        print('FAIL %s' % name)
        if detail:
            print('     ' + detail[:300].replace('\n', '\n     '))


def run(argv):
    p = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       universal_newlines=True, timeout=LIMIT)
    return p.returncode, p.stdout


def asan_check(name):
    return run(['bash', '-c', '. "${1}/platform/${2}.sh" && '
                'platform_asan_check', 'asancheck', scripts, name])


here = run(['bash', os.path.join(scripts, 'platform', 'name')])[1].strip()

for name in ('linux', 'freebsd'):
    rc, out = asan_check(name)
    check('%s: the asan build type needs nothing more' % name,
          rc == 0 and out == '', out)

rc, out = asan_check('openbsd')
check('openbsd: the asan build type is refused', rc == 1, out)
check('openbsd: the reason is told, with what to use instead',
      'not possible on OpenBSD' in out and 'debug build type' in out, out)

rc, out = asan_check('netbsd')
if rc == 0:
    check('netbsd: nothing is printed when all is there', out == '', out)
else:
    check('netbsd: the packages or the sysctl are named',
          ('sudo pkgin install clang compiler-rt' in out or
           'sudo sysctl -w security.pax.aslr.global=0' in out), out)
    check('netbsd: how to switch ASLR on again is told with the sysctl',
          'sysctl -w security.pax.aslr.global=0' not in out or
          'sysctl -w security.pax.aslr.global=1' in out, out)

# The setup script follows the check of the system it runs on.
expect, text = asan_check(here)
with tempfile.TemporaryDirectory(prefix='asancheck') as tmp:
    rc, out = run(['bash', '-c', '. "${1}/setup" -b asan "${2}"',
                   'asancheck', scripts, os.path.join(tmp, 'b')])
check('setup -b asan on %s: refused when the check says so' % here,
      (rc == 0) == (expect == 0), out)
if expect != 0:
    check('setup -b asan on %s: the check names what is missing' % here,
          text.strip().splitlines()[0] in out, out)

sys.exit(1 if fails else 0)
