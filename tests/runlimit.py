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

"""Run one test script with a limit on its run time.

usage: runlimit.py [--limit SECONDS] SCRIPT [ARGUMENT ...]

A test that waits for something that never comes (a screen that is not drawn,
a program that does not end, a LaTeX run that cannot succeed) must fail with
a message, not stand still for hours (docs/TEST-TIMEOUTS.txt).  The script is
run by the interpreter of this program with the same options as the targets
of the Makefile use (-I -B -u), in a session of its own, and its output is
passed on as it comes.  When it runs longer than the limit, the session is
ended (SIGTERM, then SIGKILL) and the line

    FAIL SCRIPT: TIMEOUT after N seconds

is printed; the exit status is then 1.  The limit is the option --limit, or
the variable TEST_LIMIT, or 1800 seconds.  Otherwise the exit status is that
of the script."""
import sys as _s; _s.dont_write_bytecode = True
import os
import signal
import subprocess
import sys

DEFAULT_LIMIT = 1800


def main():
    args = sys.argv[1:]
    limit = float(os.environ.get('TEST_LIMIT') or DEFAULT_LIMIT)

    if len(args) >= 2 and args[0] == '--limit':
        limit = float(args[1])
        args = args[2:]

    if len(args) == 0:
        print('usage: runlimit.py [--limit SECONDS] SCRIPT [ARGUMENT ...]')
        return 2

    proc = subprocess.Popen([sys.executable, '-I', '-B', '-u'] + args,
                            start_new_session=True)

    try:
        return proc.wait(timeout=limit)
    except subprocess.TimeoutExpired:
        pass

    print('FAIL %s: TIMEOUT after %g seconds (the test waits for something '
          'that does not come)' % (args[0], limit), flush=True)

    try:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait(timeout=10)
    except OSError:
        pass

    return 1


if __name__ == '__main__':
    sys.exit(main())
