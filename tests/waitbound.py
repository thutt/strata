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

"""Waits for a child process that cannot last for ever, for the tests.

A test never waits for a program without a limit (docs/TEST-TIMEOUTS.txt):
reap gives the child some seconds, then ends it with SIGKILL.  The module has
no side effect on import, so every test may use it."""
import sys as _s; _s.dont_write_bytecode = True
import os
import signal
import time


def _wait_for(pid, seconds):
    """Wait up to seconds for the child pid to end without blocking: the wait
    status, or None when it still runs (or is no child of ours)."""
    end = time.time() + seconds
    while True:
        try:
            r, st = os.waitpid(pid, os.WNOHANG)
        except OSError:
            return None
        if r != 0:
            return st
        if time.time() >= end:
            return None
        time.sleep(0.02)


def reap(pid, timeout=10):
    """End and collect the child pid.  A test never waits for a program
    without a limit (docs/TEST-TIMEOUTS.txt): the child is given timeout
    seconds, then it is killed with SIGKILL and collected.  Returns the wait
    status, or None when the child is gone already."""
    st = _wait_for(pid, timeout)
    if st is not None:
        return st
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        return None
    return _wait_for(pid, 10)
