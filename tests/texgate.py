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

"""The check of the LaTeX files that the Printer needs, for the tests.

A test that makes pages with LaTeX must not wait for a run that cannot
succeed because a file is not installed (docs/TEST-TIMEOUTS.txt): the test
calls this module first.  The one list of the files is the one of
scripts/check-tools."""
import sys as _s; _s.dont_write_bytecode = True
import os
import re
import shutil
import subprocess
import sys


def latex_missing():
    """The LaTeX files that the Printer needs and that are not installed, as
    a list of (file, package): the answer of scripts/check-tools, which has
    the one list of them.  An empty list when all are there or when LaTeX is
    not installed at all (the tests that need LaTeX skip then)."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tool = os.path.join(root, 'scripts', 'check-tools')
    if not os.path.exists(tool):
        return []
    try:
        out = subprocess.run([tool, '--run', '--quiet'], capture_output=True,
            text=True, timeout=120).stdout
    except subprocess.TimeoutExpired:
        return []
    found = []
    for line in out.split('\n'):
        m = re.match(r'\s*MISSING\s+(\S+\.(?:sty|cls|tfm))\s+\(package '
                     r'([^)]+)\)', line)
        if m is not None:
            found.append((m.group(1), m.group(2)))
    return found


def require_latex():
    """For a test that makes pages with LaTeX: when pdflatex is installed
    but a file that the Printer needs is not, the test ends at once with a
    FAIL that names every missing file and its package: the LaTeX run that
    the test would start cannot succeed, and a wait for it has no end."""
    if shutil.which('pdflatex') is None:
        return
    missing = latex_missing()
    if missing:
        print('FAIL LaTeX is installed but the Printer needs files that are '
              'missing (run scripts/check-tools):')
        for name, pkg in missing:
            print('     %s (package %s)' % (name, pkg))
        sys.exit(1)
