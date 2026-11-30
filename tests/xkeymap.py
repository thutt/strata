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

"""The function keys of the Xvfb display of an X11 test (worklist W118).

On Ubuntu 24.04 and 26.04 the keyboard map of Xvfb gives F1 to F12 the type
CTRL+ALT, so that a key that xdotool sends to the focused window is another
key (F12 does not open the menu bar, the panels of the tests are not reached
and the fields look as if they took no typed text).  The tests that send the
keys without naming a window must give the function keys one level, as the
keyboard of a person has them.  The cause of the failures of
tests/xpanelfields.py and tests/xpanelcursor.py on a virtual machine was this
map, not the lack of a window manager.

    import xkeymap
    xkeymap.one_level_function_keys(display)
"""
import sys as _s; _s.dont_write_bytecode = True
import re, shutil, subprocess

LIMIT = 600


def one_level_function_keys(display):
    """Read the keyboard map of the display, replace the type CTRL+ALT of the
    keys F1 to F12 by ONE_LEVEL and load the map again."""
    if shutil.which('xkbcomp') is None:
        return

    km = subprocess.run(['xkbcomp', '-xkb', display, '-'],
                        capture_output=True, text=True, timeout=LIMIT).stdout
    km = re.sub(r'(key <FK\d\d> \{\s*)type= "CTRL\+ALT",\s*'
                r'symbols\[Group1\]= \[\s*(F\d+),[^\]]*\]',
                r'\1type= "ONE_LEVEL", symbols[Group1]= [ \2 ]', km)
    subprocess.run(['xkbcomp', '-w0', '-', display], input=km, text=True,
                   capture_output=True, timeout=LIMIT)
