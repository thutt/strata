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
of the id that the tests may name; the option --os; the choice of the OS and
the revision (STRATA_IMAGE_OS and STRATA_IMAGE_REVISION); the option
--system; and that the id of the real machine, where it has one, is of the
right form.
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
FORM = re.compile(r'^(ubuntu|fedora|rocky|freebsd|netbsd|openbsd)-'
                  r'[0-9][0-9.]*-[a-z0-9_]+$')
UBUNTU = 'NAME="Ubuntu"\nID=ubuntu\nID_LIKE=debian\nVERSION_ID="26.04"\n'


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name +
          ('' if cond else '\n' + str(extra)))
    fails += 0 if cond else 1


def ask(kernel='Linux', release='6.8.0', machine='x86_64', osrelease=None,
        args=(), image=None, choice=None):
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

    if choice is not None:
        env.update(choice)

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
    st, out, err = ask(osrelease='ID=fedora\nVERSION_ID=45\n')
    check('Fedora 45 on x86_64', st == 0 and out == 'fedora-45-x86_64',
          (st, out, err))
    st, out, err = ask(osrelease='ID="rocky"\nID_LIKE="rhel centos fedora"\n'
                       'VERSION_ID="10.3"\n', machine='aarch64')
    check('Rocky Linux 10.3 on aarch64',
          st == 0 and out == 'rocky-10.3-aarch64', (st, out, err))
    st, out, err = ask(osrelease='ID=almalinux\nVERSION_ID="10.0"\n')
    check('AlmaLinux has no install text and is refused',
          st == 1 and out == '' and 'almalinux' in err, (st, out, err))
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
          'ubuntu, fedora, rocky, freebsd, netbsd, openbsd' in err,
          (st, out, err))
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

    # The systems for which an image is certified (--certified).  The file
    # scripts/platform/certified is the only place with the list.
    table = os.path.join(os.path.dirname(tool), 'certified')
    lines = [x for x in open(table).read().split('\n')
             if x != '' and not x.startswith('#')]
    entries = {}

    for x in lines:
        key, sep, words = x.partition(': ')
        entries[key] = words

    check('the table has well formed lines only: an image id, a colon, a '
          'space and words, and no id twice',
          len(entries) == len(lines) and
          all(FORM.match(k) is not None and words != '' and
              words.isascii() and len(k + ': ' + words) <= 80
              for k, words in entries.items()), lines)
    certified = entries.get('ubuntu-26.04-x86_64', '')
    st, out, err = ask(args=('--certified', 'ubuntu-26.04-x86_64'))
    check('--certified: the Ubuntu 26.04 image is certified for the systems '
          'of its line of the table, which include Debian 13',
          st == 0 and out == certified and 'Debian 13' in out and
          'Ubuntu 24.04' in out and 'Ubuntu 26.04' in out, (st, out, err))
    st, out, err = ask(args=('--certified', 'ubuntu-24.04-x86_64'))
    check('--certified: an image that has no line is certified for its own '
          'system only', st == 0 and out == 'Ubuntu 24.04 on x86_64',
          (st, out, err))
    st, out, err = ask(args=('--certified', 'ubuntu-26.04-aarch64'))
    check('--certified: the same version on another processor has no line',
          st == 0 and out == 'Ubuntu 26.04 on aarch64', (st, out, err))

    for image, words in (('freebsd-15.0-amd64', 'FreeBSD 15.0 on amd64'),
                         ('netbsd-11.1-amd64', 'NetBSD 11.1 on amd64'),
                         ('openbsd-8.0-amd64', 'OpenBSD 8.0 on amd64')):
        st, out, err = ask(args=('--certified', image))
        check('--certified: %s is certified for its own system only' % image,
              st == 0 and out == words, (st, out, err))

    st, out, err = ask(args=('--certified', 'linux-6.8-x86_64'))
    check('--certified: an id of the old kind is refused',
          st == 1 and 'not an image id' in err, (st, out, err))
    st, out, err = ask(args=('--certified',))
    check('--certified: without an id it is refused',
          st == 1 and 'needs an image id' in err, (st, out, err))
    st, out, err = ask(kernel='Darwin', release='24.1.0', machine='arm64',
                       args=('--certified', 'ubuntu-26.04-x86_64'))
    check('--certified does not look at the machine: it answers on any '
          'system', st == 0 and out == certified, (st, out, err))

    # The list of the certified systems is in one place only.
    words = certified
    root = os.path.dirname(here)
    elsewhere = []

    for base, dirs, files in os.walk(os.path.join(root, 'scripts')):
        for fn in files:
            path = os.path.join(base, fn)

            if path == table or fn.endswith('.pyc'):
                continue

            try:
                if words in open(path, errors='replace').read():
                    elsewhere.append(os.path.relpath(path, root))
            except OSError:
                pass

    check('the list of the certified systems of the Ubuntu image is in '
          'scripts/platform/certified and in no other file of scripts/',
          words != '' and elsewhere == [], elsewhere)

    # The choice of the OS and the revision (STRATA_IMAGE_OS and
    # STRATA_IMAGE_REVISION, set by the options --os and --revision).
    DEBIAN = 'ID=debian\nVERSION_ID="13"\n'
    both = {'STRATA_IMAGE_OS': 'ubuntu', 'STRATA_IMAGE_REVISION': '26.04'}
    st, out, err = ask(osrelease=DEBIAN, choice=both)
    check('choice: both parts on a Debian make ubuntu-26.04-x86_64',
          st == 0 and out == 'ubuntu-26.04-x86_64', (st, out, err))
    st, out, err = ask(osrelease=DEBIAN, machine='aarch64', choice=both)
    check('choice: the architecture is that of the machine',
          st == 0 and out == 'ubuntu-26.04-aarch64', (st, out, err))
    st, out, err = ask(osrelease=DEBIAN,
                       choice={'STRATA_IMAGE_OS': 'Ubuntu',
                               'STRATA_IMAGE_REVISION': '24.04'})
    check('choice: the OS is made lower case',
          st == 0 and out == 'ubuntu-24.04-x86_64', (st, out, err))
    st, out, err = ask(osrelease=DEBIAN, args=('--os',), choice=both)
    check('choice: --os prints the chosen OS', st == 0 and out == 'ubuntu',
          (st, out, err))
    st, out, err = ask(osrelease=DEBIAN, choice={'STRATA_IMAGE_OS': 'ubuntu'})
    check('choice: the OS alone on a Debian is refused and the message names '
          'both options', st == 1 and out == '' and '--revision' in err and
          '--os' in err, (st, out, err))
    st, out, err = ask(osrelease=DEBIAN,
                       choice={'STRATA_IMAGE_REVISION': '26.04'})
    check('choice: the revision alone on a Debian is refused and the message '
          'names both options', st == 1 and out == '' and '--os' in err,
          (st, out, err))
    st, out, err = ask(osrelease=UBUNTU.replace('26.04', '24.04'),
                       choice={'STRATA_IMAGE_REVISION': '26.04'})
    check('choice: the revision alone on an Ubuntu replaces only the revision',
          st == 0 and out == 'ubuntu-26.04-x86_64', (st, out, err))
    st, out, err = ask(osrelease=UBUNTU, choice={'STRATA_IMAGE_OS': 'ubuntu'})
    check('choice: the OS alone, the same as the machine, changes nothing',
          st == 0 and out == 'ubuntu-26.04-x86_64', (st, out, err))
    st, out, err = ask(osrelease=UBUNTU, choice={'STRATA_IMAGE_OS': 'freebsd'})
    check('choice: another OS alone is refused: the revision of the machine '
          'is not a revision of it', st == 1 and 'revision' in err,
          (st, out, err))
    st, out, err = ask(kernel='FreeBSD', release='15.0-RELEASE',
                       machine='amd64',
                       choice={'STRATA_IMAGE_OS': 'netbsd',
                               'STRATA_IMAGE_REVISION': '11.1'})
    check('choice: a BSD can be named for another BSD, with both parts',
          st == 0 and out == 'netbsd-11.1-amd64', (st, out, err))
    st, out, err = ask(osrelease=DEBIAN,
                       choice={'STRATA_IMAGE_OS': 'debian',
                               'STRATA_IMAGE_REVISION': '13'})
    check('choice: an OS that has no install text is refused with the list',
          st == 1 and
          'ubuntu, fedora, rocky, freebsd, netbsd, openbsd' in err,
          (st, out, err))
    for bad in ('a b', '26/04', '.04', 'x', '26.04\n7'):
        st, out, err = ask(osrelease=DEBIAN,
                           choice={'STRATA_IMAGE_OS': 'ubuntu',
                                   'STRATA_IMAGE_REVISION': bad})
        check('choice: the revision %r is refused' % bad,
              st == 1 and out == '' and 'revision' in err, (st, out, err))
    st, out, err = ask(image='ubuntu-26.04-x86_64',
                       choice={'STRATA_IMAGE_OS': 'freebsd',
                               'STRATA_IMAGE_REVISION': '15.0'})
    check('choice: it replaces its parts of the id that a test names',
          st == 0 and out == 'freebsd-15.0-x86_64', (st, out, err))

    # The option --system: the name of the real system.
    st, out, err = ask(osrelease=DEBIAN.replace(
        'ID=debian', 'ID=debian\nPRETTY_NAME="Debian GNU/Linux 13 (trixie)"'),
        args=('--system',))
    check('--system prints PRETTY_NAME of os-release on Linux',
          st == 0 and out == 'Debian GNU/Linux 13 (trixie)', (st, out, err))
    st, out, err = ask(osrelease=DEBIAN, args=('--system',))
    check('--system without PRETTY_NAME prints uname -sr',
          st == 0 and out == 'Linux 6.8.0', (st, out, err))
    st, out, err = ask(kernel='NetBSD', release='11.1', machine='amd64',
                       args=('--system',))
    check('--system on a BSD prints uname -sr', st == 0 and
          out == 'NetBSD 11.1', (st, out, err))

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
