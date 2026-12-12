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

"""Test of scripts/strata-collect-release.

    python3 -I -B tests/collectrelease.py

The test makes the three files of each image (a tarball with a payload, its
checksum file and the instructions) in folders of its own, and checks that
the tool collects them into one folder with SHA256SUMS and RELEASE-INDEX.txt,
and refuses: a missing OS, a wrong checksum, a wrong top directory,
instructions that differ from those in the tarball, a file that is in two
folders with different contents, an old name without the version and the
architecture, and an output folder that is not empty.  An image is named by
its id, OS-OSVERSION-ARCH, for example ubuntu-26.04-x86_64.
"""
import sys as _s; _s.dont_write_bytecode = True
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile

here = os.path.dirname(os.path.abspath(__file__))
tool = os.path.join(os.path.dirname(here), 'scripts', 'strata-collect-release')
SYSTEMS = ('ubuntu-26.04-x86_64', 'freebsd-15.0-amd64',
           'netbsd-11.1-amd64', 'openbsd-8.0-amd64')
VERSION = '2.2.0'
fails = 0
tmp = tempfile.mkdtemp(prefix='collect')


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name +
          ('' if cond else '\n' + str(extra)))
    fails += 0 if cond else 1


def make(folder, system, top=None, text=None, inside=None, sums=None):
    """The three files of one system in folder."""
    os.makedirs(folder, exist_ok=True)
    name = 'strata-%s-%s' % (VERSION, system)
    top = top or name
    text = text if text is not None else (
        'Install %s.tar.xz on %s.\n' % (name, system)).encode()
    inside = inside if inside is not None else text
    path = os.path.join(folder, name + '.tar.xz')

    with tarfile.open(path, 'w:xz') as tf:
        for rel, data in (('INSTALL-%s.txt' % system, inside),
                          ('payload/share/strata/doc/a.doc', b'doc'),
                          ('payload/share/strata/pdf/a.pdf', b'pdf')):
            info = tarfile.TarInfo(top + '/' + rel)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))

    with open(path, 'rb') as f:
        digest = hashlib.sha256(f.read()).hexdigest()

    with open(path + '.sha256', 'w') as f:
        f.write(sums if sums is not None else
                '%s  %s.tar.xz\n' % (digest, name))

    with open(os.path.join(folder, 'INSTALL-%s.txt' % system), 'wb') as f:
        f.write(text)


def run(out, *dirs, extra=(), six=False):
    # The release of these tests has four systems; the two of the Red Hat
    # family are left out, unless the call is for all six.
    left = () if six else ('--allow-missing', 'fedora',
                           '--allow-missing', 'rocky')
    r = subprocess.run([sys.executable, '-I', '-B', tool, VERSION, out] +
                       list(dirs) + list(extra) + list(left),
                       capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def fresh(name):
    d = os.path.join(tmp, name)
    shutil.rmtree(d, ignore_errors=True)
    return d


try:
    # All four systems, in two folders as they would come from two machines.
    a, b, out = fresh('a'), fresh('b'), fresh('out')

    for s in SYSTEMS[:2]:
        make(a, s)

    for s in SYSTEMS[2:]:
        make(b, s)

    st, text = run(out, a, b)
    names = sorted(os.listdir(out)) if os.path.isdir(out) else []
    check('all four images are collected', st == 0, text)
    check('the folder holds the 12 files, SHA256SUMS and RELEASE-INDEX.txt',
          len(names) == 14 and 'SHA256SUMS' in names and
          'RELEASE-INDEX.txt' in names, names)
    sums = open(os.path.join(out, 'SHA256SUMS')).read().split('\n') \
        if 'SHA256SUMS' in names else []
    check('SHA256SUMS has a line for each tarball, as sha256sum -c reads it',
          len([x for x in sums if x]) == 4 and all(
              len(x.split('  ')) == 2 and x.endswith('.tar.xz')
              for x in sums if x), sums)
    index = open(os.path.join(out, 'RELEASE-INDEX.txt')).read() \
        if 'RELEASE-INDEX.txt' in names else ''
    check('the index names each image, its file and its check',
          all(('strata-%s-%s.tar.xz' % (VERSION, s)) in index and
              ('INSTALL-%s.txt' % s) in index for s in SYSTEMS) and
          'sha256 -c' in index and 'cksum -a sha256 -c' in index, index)
    check('the index says in words which system and processor each is for',
          'Ubuntu 26.04 on x86_64' in index and
          'FreeBSD 15.0 on amd64' in index and
          'NetBSD 11.1 on amd64' in index and
          'OpenBSD 8.0 on amd64' in index and
          'one version of' in index, index)
    table = {}
    with open(os.path.join(os.path.dirname(here), 'scripts', 'platform',
                           'certified')) as f:
        for line in f.read().split('\n'):
            key, sep, words = line.partition(': ')
            if sep != '' and not line.startswith('#'):
                table[key] = words
    flat = ' '.join(index.split())
    check('the index says for which systems each image is certified: the '
          'line of scripts/platform/certified where there is one, else the '
          'system of the image itself',
          all(('certified for: ' + table.get(s, '')) in flat or
              ('certified for: ' + {'ubuntu': 'Ubuntu', 'freebsd': 'FreeBSD',
                                    'netbsd': 'NetBSD',
                                    'openbsd': 'OpenBSD'}[s.split('-')[0]] +
               ' ' + s.split('-')[1] + ' on ' + s.split('-')[2]) in flat
              for s in SYSTEMS) and
          'is not tested on any other' in flat and
          'tested only' not in flat, index)
    check('the index is ASCII and has no line over 80 columns',
          index.isascii() and all(len(x) <= 80 for x in index.split('\n')))

    # The Red Hat family: six systems are collected when all have an image.
    six_out, six_in = fresh('out6'), fresh('in6')

    for s in SYSTEMS + ('fedora-45-x86_64', 'rocky-10.3-x86_64'):
        make(six_in, s)

    st, text = run(six_out, six_in, six=True)
    names = sorted(os.listdir(six_out)) if os.path.isdir(six_out) else []
    check('all six images are collected (18 files, SHA256SUMS and the index)',
          st == 0 and len(names) == 20, (text, names))
    st, text = run(fresh('out6b'), six_in, extra=('--allow-missing', 'linux'),
                   six=True)
    check('--allow-missing takes only the six systems', st == 2, text)
    st, text = run(fresh('out6c'), a, b, six=True)
    check('without Fedora and Rocky images the release of six is refused',
          st == 1 and 'fedora' in text and 'rocky' in text, text)

    # An OS that is missing.
    out = fresh('out2')
    c = fresh('c')

    for s in SYSTEMS[:3]:
        make(c, s)

    st, text = run(out, c)
    check('a missing OS is refused and nothing is collected',
          st == 1 and 'openbsd' in text and not os.path.exists(out), text)
    st, text = run(out, c, extra=('--allow-missing', 'openbsd'))
    check('--allow-missing lets one OS be left out',
          st == 0 and len(os.listdir(out)) == 11, text)
    st, text = run(fresh('out2b'), c, extra=('--allow-missing', 'linux'))
    check('--allow-missing takes an OS: linux is not one (status 2)',
          st == 2, text)

    # Two versions of the same OS are two images of one release.
    out, two = fresh('out2c'), fresh('two')

    for s in SYSTEMS + ('ubuntu-24.04-x86_64',):
        make(two, s)

    st, text = run(out, two)
    sums = open(os.path.join(out, 'SHA256SUMS')).read().split('\n') \
        if st == 0 else []
    check('two versions of one OS are both collected',
          st == 0 and len([x for x in sums if x]) == 5 and
          any('ubuntu-24.04-x86_64' in x for x in sums), text)

    # The old names, without the version and the architecture.
    out, old = fresh('out2d'), fresh('old')

    for s in SYSTEMS[1:]:
        make(old, s)

    make(old, 'linux')
    st, text = run(out, old)
    check('the old name strata-VERSION-linux is refused',
          st == 1 and 'linux' in text and 'OS-OSVERSION-ARCH' in text and
          not os.path.exists(out), text)

    # A wrong checksum.
    out, d = fresh('out3'), fresh('d')

    for s in SYSTEMS:
        make(d, s, sums=('0' * 64 + '  strata-%s-%s.tar.xz\n' %
                         (VERSION, s)) if s.startswith('netbsd') else None)

    st, text = run(out, d)
    check('a wrong checksum is refused and names the image',
          st == 1 and 'netbsd-11.1-amd64' in text and 'checksum' in text and
          not os.path.exists(out), text)

    # A wrong top directory.
    out, e = fresh('out4'), fresh('e')

    for s in SYSTEMS:
        make(e, s, top='strata-%s' % VERSION if s.startswith('freebsd')
             else None)

    st, text = run(out, e)
    check('a wrong top directory is refused',
          st == 1 and 'freebsd' in text and 'directory' in text, text)

    # Instructions that differ from the ones inside the tarball.
    out, g = fresh('out5'), fresh('g')

    for s in SYSTEMS:
        make(g, s, inside=b'other text\n' if s.startswith('ubuntu') else None)

    st, text = run(out, g)
    check('instructions that differ from those in the tarball are refused',
          st == 1 and 'ubuntu-26.04-x86_64' in text and
          'not the one inside' in text, text)

    # The same file twice with different contents.
    out, h1, h2 = fresh('out6'), fresh('h1'), fresh('h2')

    for s in SYSTEMS:
        make(h1, s)

    make(h2, 'ubuntu-26.04-x86_64',
         text=b'different, but the tarball names it\n')
    st, text = run(out, h1, h2)
    check('a file in two folders with different contents is refused',
          st == 1 and 'more than one folder' in text, text)

    # An output folder that is not empty, a wrong use.
    out = fresh('out7')
    os.makedirs(out)
    open(os.path.join(out, 'old'), 'w').close()
    st, text = run(out, a, b)
    check('an output folder that is not empty is refused', st == 1, text)
    st, text = run(fresh('out8'))
    check('a call without folders is a wrong use (status 2)', st == 2, text)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('collectrelease: %s' % ('all passed' if fails == 0 else
                              '%d FAILURES' % fails))
sys.exit(1 if fails else 0)
