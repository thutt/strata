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

"""Waits for events, not for times (worklist W118; docs/TEST-TIMEOUTS.txt).

A test that sends a key to a program and then reads the screen after a fixed
pause reads a screen that is not drawn yet when the machine is loaded.  The
event that the test wants is that the program has handled its input.  The
input is in the socket of the program when xdotool returns, so the program is
runnable (state R in /proc) until it has handled the input and drawn the
screen, and blocked (state S) after that.

    import xrest
    xrest.at_rest(pid)                the program has handled its input
    xrest.rest_screen(pid, screen)    and the screen has stopped changing
    xrest.until(pred)                 a condition has come true

Every wait has a limit (60 seconds unless the call says another); the limit
only ends a program that never rests or a condition that never comes, and
the checks of the test fail then, as they must.  tests/xresttest.py tests
these functions.
"""
import sys as _s; _s.dont_write_bytecode = True
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostsys

LIMIT = 60.0

# The process must be blocked for this many samples in a row, 20 ms apart: a
# program that sleeps for a few milliseconds between two frames (the glide of
# a scroll sleeps 10 ms between its steps) is blocked now and then while it
# works, and must not be taken for a program at rest.
SAMPLES = 8


def asleep(pid):
    """Whether the process is blocked (state S), or gone."""
    one = hostsys.process(pid)

    return one is None or one[0] in ('S', 'Z', 'X')


def step(pid, seen, used):
    """One sample of the process: the new count of samples in a row in which
    it was blocked and had used no processor time since the first of them,
    and the processor time of that first sample.  A process that is gone
    counts as at rest for ever."""
    if hostsys.process(pid) is None:
        return SAMPLES, used

    if not asleep(pid):
        return 0, None

    now = hostsys.cpu_seconds(pid)

    if seen == 0 or now != used:
        return 1, now

    return seen + 1, used


def at_rest(pid, limit=LIMIT):
    """Wait until the process is blocked for SAMPLES samples in a row, 20 ms
    apart, or gone, and has used no processor time meanwhile.  The result is
    False when the limit ended the wait.

    The processor time is what makes the wait right on a machine where a
    sample takes long (the BSD systems run ps for each one): a program that
    works for 6 ms and sleeps for 10 ms is found asleep by most samples, and
    8 in a row come by chance, but it has used processor time between the
    first and the last of them."""
    end = time.time() + limit
    seen = 0
    used = None

    while time.time() < end:
        seen, used = step(pid, seen, used)

        if seen >= SAMPLES:
            return True

        time.sleep(0.02)

    return False


def rest_screen(pid, screen, limit=LIMIT, quiet=0.2):
    """Wait until the process is blocked for SAMPLES samples in a row, 20 ms
    apart, and the text that screen() returns has not changed for quiet
    seconds.  The result is the last screen."""
    end = time.time() + limit
    seen = 0
    used = None
    last = screen()
    since = time.time()

    while time.time() < end:
        s = screen()

        if s != last:
            last = s
            since = time.time()
            seen = 0
            used = None
        elif time.time() - since >= quiet:
            seen, used = step(pid, seen, used)

            if seen >= SAMPLES:
                return s

        time.sleep(0.02)

    return last


def until(pred, limit=LIMIT):
    """Wait until pred() is true, for up to limit seconds, and return its
    value then."""
    end = time.time() + limit

    while not pred() and time.time() < end:
        time.sleep(0.05)

    return pred()
