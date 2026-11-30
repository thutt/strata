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

"""Tests the waits of tests/xrest.py with a stand-in for a program: a process
that sleeps, works for 1.5 seconds when it gets SIGUSR1, and writes a file
that stands for the screen at the start and at the end of that work.

    python3 -I -B tests/xresttest.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, signal, subprocess, sys, tempfile, time

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import xrest

fails = 0
STAND_IN = r'''
import os, signal, sys, time
shot = sys.argv[1]
open(shot, 'w').write('idle')
def work(sig, frame):
    open(shot, 'w').write('working')
    end = time.time() + 1.5
    while time.time() < end:
        pass
    open(shot, 'w').write('done')
def glide(sig, frame):
    # Frames with a sleep of 10 ms between them, like the glide of a scroll:
    # the program is blocked now and then while it works.
    open(shot, 'w').write('gliding')
    for _ in range(60):
        end = time.time() + 0.006
        while time.time() < end:
            pass
        time.sleep(0.01)
    open(shot, 'w').write('glided')
signal.signal(signal.SIGUSR1, work)
signal.signal(signal.SIGUSR2, glide)
open(shot + '.ready', 'w').write('ready')
while True:
    time.sleep(0.05)
'''


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
          + str(extra)))
    fails += 0 if cond else 1


def screen_of(shot):
    def screen():
        try:
            return open(shot).read()
        except OSError:
            return ''

    return screen


tmp = tempfile.mkdtemp()
shot = os.path.join(tmp, 'screen')
p = subprocess.Popen([sys.executable, '-I', '-B', '-c', STAND_IN, shot])

try:
    check('the stand-in starts', xrest.until(
        lambda: os.path.exists(shot + '.ready'), 30.0))
    check('a program that sleeps is at rest at once',
          xrest.at_rest(p.pid, 10.0))

    # The input arrives: the stand-in works for 1.5 seconds.  A wait that
    # returns before the work is done reads the screen too early.
    os.kill(p.pid, signal.SIGUSR1)
    t0 = time.time()
    got = xrest.at_rest(p.pid, 30.0)
    took = time.time() - t0
    check('at_rest waits while the program works (about 1.5 seconds)',
          got and took >= 1.2 and screen_of(shot)() == 'done',
          (got, took, screen_of(shot)()))

    os.kill(p.pid, signal.SIGUSR1)
    s = xrest.rest_screen(p.pid, screen_of(shot), 30.0)
    check('rest_screen returns the screen when the work is done', s == 'done',
          s)

    os.kill(p.pid, signal.SIGUSR1)
    t0 = time.time()
    got = xrest.at_rest(p.pid, 0.3)
    check('at_rest ends at its limit for a program that works on',
          got is False and time.time() - t0 < 1.4, (got, time.time() - t0))
    xrest.at_rest(p.pid, 30.0)

    # The work of a glide: 60 frames of 6 ms of work and 10 ms of sleep.
    os.kill(p.pid, signal.SIGUSR2)
    t0 = time.time()
    got = xrest.at_rest(p.pid, 30.0)
    took = time.time() - t0
    check('at_rest does not take the sleeps between frames for rest (about '
          '1 second)', got and took >= 0.8 and screen_of(shot)() == 'glided',
          (got, took, screen_of(shot)()))

    t0 = time.time()
    check('until ends at its limit when the condition never comes',
          xrest.until(lambda: False, 0.4) is False and
          0.35 <= time.time() - t0 < 1.5)
    t0 = time.time()
    check('until returns when the condition has come',
          xrest.until(lambda: time.time() - t0 > 0.5, 10.0) is True)
finally:
    p.kill()
    p.wait(timeout=60)

check('a program that is gone is at rest', xrest.at_rest(p.pid, 5.0))
print('xresttest: %d failures' % fails)
sys.exit(1 if fails else 0)
