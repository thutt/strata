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

"""What differs between operating systems is in the platform files only:
src/platform_NAME.c for the programs, scripts/platform for the scripts and
the Makefiles.  This test fails when another source file of the programs
tests for a system or reads /proc, or when another script or Makefile asks
the machine what it is.

    python3 -I -B tests/platformrules.py
"""
import sys as _s; _s.dont_write_bytecode = True
import glob
import os
import re
import sys

project = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = 0


def check(name, bad):
    global fails
    if bad:
        fails += 1
        print('FAIL %s' % name)
        for line in bad[:20]:
            print('     ' + line)
    else:
        print('ok   %s' % name)


def find(patterns, expression, skip=()):
    found = []
    for pattern in patterns:
        for path in sorted(glob.glob(os.path.join(project, pattern))):
            rel = os.path.relpath(path, project)
            if os.path.isdir(path) or any(re.match(s, rel) for s in skip):
                continue
            with open(path, encoding='utf-8', errors='replace') as f:
                for number, line in enumerate(f, 1):
                    if expression.search(line):
                        found.append('%s:%d: %s' % (rel, number,
                                                    line.strip()[:60]))
    return found


C = ('src/*.c', 'src/*.h', 'tools/dviview/src/*.c', 'tools/dviview/src/*.h',
     'tests/*.c')
# memshim.c is a study tool for Linux that no target builds.
C_SKIP = (r'src/platform_\w+\.c$', r'tests/memshim\.c$')
check('no source file but a platform file tests for a system',
      find(C, re.compile(r'__linux|__gnu_linux__|__FreeBSD__|__NetBSD__|'
                         r'__OpenBSD__|__APPLE__|_GNU_SOURCE.*platform'),
           C_SKIP))
check('no source file but a platform file reads /proc',
      find(C, re.compile(r'"/proc/'), C_SKIP))
check('no script or Makefile but those of scripts/platform asks the system',
      find(('scripts/*', 'Makefile', 'tools/dviview/Makefile'),
           re.compile(r'\buname\b|/etc/os-release|\$\{?OSTYPE')))

names = sorted(os.path.basename(p)[len('platform_'):-len('.c')]
               for p in glob.glob(os.path.join(project, 'src',
                                               'platform_*.c')))
missing = []
for name in names:
    for part in ('.sh', '.mk'):
        path = os.path.join(project, 'scripts', 'platform', name + part)
        if not os.path.isfile(path):
            missing.append('scripts/platform/%s%s' % (name, part))
check('every platform source has its files in scripts/platform', missing)

# Every file of a system defines what the file of Linux defines.
defined = re.compile(r'^(?:function )?(platform_\w+)(?:=|=\(|$)', re.M)


def names_of(name):
    with open(os.path.join(project, 'scripts', 'platform', name + '.sh'),
              encoding='utf-8') as f:
        return set(defined.findall(f.read()))


linux = names_of('linux')
lacking = ['%s.sh lacks %s' % (name, item)
           for name in names if name != 'linux'
           for item in sorted(linux - names_of(name))]
check('every file NAME.sh defines what linux.sh defines', lacking)


# The list of every system names the programs and TeX files of the Linux
# list; a system with TeX in smaller packages may name more files.
def listed(path):
    with open(os.path.join(project, 'scripts', path), encoding='utf-8') as f:
        return set((r[0], r[1]) for r in
                   (line.split('|') for line in f if not line.startswith('#'))
                   if r[0] in ('prog', 'oneof', 'tex'))


differ = []
for name in names:
    path = os.path.join('platform', name + '.prereqs')
    if name == 'linux':
        continue
    if not os.path.isfile(os.path.join(project, 'scripts', path)):
        differ.append('scripts/%s is missing' % path)
    elif not listed('prereqs.list') <= listed(path):
        differ.append('scripts/%s: %s' % (path, sorted(
            listed('prereqs.list') - listed(path))[:4]))
check('the list of every system has the items of prereqs.list', differ)

sys.exit(1 if fails else 0)
