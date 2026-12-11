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

"""Test of scripts/platform/image-id.

    python3 -I -B tests/imageid.py

The tool prints the image id of a machine: OS-OSVERSION-ARCH, for example
ubuntu-26.04-x86_64.  The test makes up the machine: a file that stands for
/etc/os-release and the output of uname -s, -r and -m (the variables
STRATA_TEST_OS_RELEASE and STRATA_TEST_UNAME_S, _R and _M).  It checks the
four supported systems, a suffix of the release of a BSD system, an
unsupported system, a missing VERSION_ID and an odd architecture; the form
of the id that the tests may name; the option --os; and that the id of the
real machine, where it has one, is of the right form.
"""
import sys as _s; _s.dont_write_bytecode = True
import os
import re
import shutil
import subprocess
import sys
import tempfile

here = os.path.dirname(os.path.abspath(__file__))
tool = os.path.join(os.path.dirname(here), 'scripts', 'platform', 'image-id')
fails = 0
tmp = tempfile.mkdtemp(prefix='imageid')
FORM = re.compile(r'^(ubuntu|freebsd|netbsd|openbsd)-[0-9][0-9.]*-[a-z0-9_]+$')
UBUNTU = 'NAME="Ubuntu"\nID=ubuntu\nID_LIKE=debian\nVERSION_ID="26.04"\n'


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name +
          ('' if cond else '\n' + str(extra)))
    fails += 0 if cond else 1


def ask(kernel='Linux', release='6.8.0', machine='x86_64', osrelease=None,
        args=(), image=None):
    """Run the tool on a made-up machine: its status and its output."""
    env = {'PATH': os.environ['PATH'],
           'STRATA_TEST_UNAME_S': kernel,
           'STRATA_TEST_UNAME_R': release,
           'STRATA_TEST_UNAME_M': machine}

    if osrelease is not None:
        path = os.path.join(tmp, 'os-release')

        with open(path, 'w') as f:
            f.write(osrelease)

        env['STRATA_TEST_OS_RELEASE'] = path
    else:
        env['STRATA_TEST_OS_RELEASE'] = os.path.join(tmp, 'none')

    if image is not None:
        env['STRATA_TEST_IMAGE_ID'] = image

    r = subprocess.run(['bash', tool] + list(args), env=env,
                       capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


try:
    st, out, err = ask(osrelease=UBUNTU)
    check('Ubuntu 26.04 on x86_64', st == 0 and out == 'ubuntu-26.04-x86_64',
          (st, out, err))
    st, out, err = ask(osrelease=UBUNTU.replace('26.04', '24.04'),
                       machine='aarch64')
    check('Ubuntu 24.04 on aarch64',
          st == 0 and out == 'ubuntu-24.04-aarch64', (st, out, err))
    st, out, err = ask(kernel='FreeBSD', release='15.0-RELEASE',
                       machine='amd64')
    check('FreeBSD 15.0-RELEASE is freebsd-15.0-amd64',
          st == 0 and out == 'freebsd-15.0-amd64', (st, out, err))
    st, out, err = ask(kernel='FreeBSD', release='15.0-RELEASE-p3',
                       machine='amd64')
    check('the suffix -RELEASE-p3 of FreeBSD is left out',
          st == 0 and out == 'freebsd-15.0-amd64', (st, out, err))
    st, out, err = ask(kernel='FreeBSD', release='14.2-STABLE',
                       machine='arm64')
    check('the suffix -STABLE is left out',
          st == 0 and out == 'freebsd-14.2-arm64', (st, out, err))
    st, out, err = ask(kernel='NetBSD', release='11.1', machine='amd64')
    check('NetBSD 11.1', st == 0 and out == 'netbsd-11.1-amd64',
          (st, out, err))
    st, out, err = ask(kernel='OpenBSD', release='8.0', machine='amd64')
    check('OpenBSD 8.0', st == 0 and out == 'openbsd-8.0-amd64',
          (st, out, err))
    st, out, err = ask(kernel='OpenBSD', release='8', machine='amd64')
    check('a release with a major number only gets .0',
          st == 0 and out == 'openbsd-8.0-amd64', (st, out, err))
    st, out, err = ask(kernel='OpenBSD', release='8.0', machine='Amd64')
    check('the architecture is made lower case',
          out == 'openbsd-8.0-amd64', (st, out, err))
    st, out, err = ask(kernel='FreeBSD', release='15.0-RELEASE',
                       machine='x86 64')
    check('a space in the architecture becomes an underscore',
          st == 0 and out == 'freebsd-15.0-x86_64', (st, out, err))

    # What is refused.
    st, out, err = ask(osrelease='ID=debian\nVERSION_ID="13"\n')
    check('Debian has no install text and is refused with the list',
          st == 1 and out == '' and 'debian' in err and
          'ubuntu, freebsd, netbsd, openbsd' in err, (st, out, err))
    st, out, err = ask(kernel='Darwin', release='24.1.0', machine='arm64')
    check('an unsupported kernel is refused', st == 1 and 'darwin' in err,
          (st, out, err))
    st, out, err = ask(osrelease='NAME="Ubuntu"\nID=ubuntu\n')
    check('an Ubuntu without VERSION_ID is refused',
          st == 1 and 'VERSION_ID' in err, (st, out, err))
    st, out, err = ask()
    check('a Linux without os-release is refused',
          st == 1 and 'ID' in err, (st, out, err))
    st, out, err = ask(kernel='NetBSD', release='current', machine='amd64')
    check('a BSD release without numbers is refused',
          st == 1 and 'major.minor' in err, (st, out, err))
    st, out, err = ask(osrelease=UBUNTU, args=('--bad',))
    check('an unknown option is refused', st == 1 and '--bad' in err,
          (st, out, err))

    # The option --os.
    st, out, err = ask(osrelease=UBUNTU, args=('--os',))
    check('--os prints the OS: ubuntu', st == 0 and out == 'ubuntu',
          (st, out, err))
    st, out, err = ask(kernel='OpenBSD', release='8.0', machine='amd64',
                       args=('--os',))
    check('--os prints the OS: openbsd', st == 0 and out == 'openbsd',
          (st, out, err))

    # The id that the tests name.
    st, out, err = ask(image='freebsd-15.0-amd64')
    check('STRATA_TEST_IMAGE_ID is printed as it is',
          st == 0 and out == 'freebsd-15.0-amd64', (st, out, err))
    st, out, err = ask(image='freebsd-15.0-amd64', args=('--os',))
    check('and --os takes the OS from it', st == 0 and out == 'freebsd',
          (st, out, err))
    st, out, err = ask(image='linux-6.8-x86_64')
    check('an id of the old kind (linux) is refused',
          st == 1 and 'not an image id' in err, (st, out, err))
    st, out, err = ask(image='ubuntu-26.04')
    check('an id without the architecture is refused', st == 1, (st, out, err))

    # The real machine: an id of the right form, or the refusal.
    real = subprocess.run(['bash', tool], capture_output=True, text=True,
                          timeout=60, env={'PATH': os.environ['PATH']})
    check('the real machine has an id of the right form or is refused',
          (real.returncode == 0 and FORM.match(real.stdout.strip()) is not None)
          or (real.returncode == 1 and 'install images are made only on' in
              real.stderr), (real.returncode, real.stdout, real.stderr))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('imageid: %s' % ('all passed' if fails == 0 else '%d FAILURES' % fails))
sys.exit(1 if fails else 0)
