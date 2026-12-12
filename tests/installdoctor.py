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

"""The install ends with the report of strata-doctor (W151).

    STRATA_BUILD_DIR=... python3 -I -B tests/installdoctor.py

An ordinary user installs from the build directory into a private prefix.
The programs that the doctor looks for are simulated by a folder that
STRATA_PROGRAM_DIRS names, and the list of what it looks for is the list of
the tree (scripts/prereqs.list) without the folders and the libraries, which
are the same on no two machines.  The checks:

  - with every program missing the install is made, status 0, and its last
    output is the report of the doctor: the heading, every missing program
    and file with its package and what is lost without it, the command of an
    administrator, and nothing after that;
  - the report names the programs and the LaTeX files that LaTeX markers
    and equations need: latex, pdflatex, dvipng, pdftoppm, pdfinfo and
    standalone.cls, with texlive-latex-base, texlive-latex-extra, dvipng and
    poppler-utils;
  - with the TeX programs there and one LaTeX file missing the report names
    that file and its package, and nothing else;
  - with nothing missing the last output is the one line that says so, and
    the older warning of the install is not printed;
  - with --quiet the report of a machine with nothing missing is not
    printed, and the report of a machine with something missing is;
  - a doctor that cannot run is reported, with its status, and the install
    status stays 0;
  - --no-prereqs and --dry-run print no report;
  - the list names pdfinfo and standalone.cls.

The variable STRATA_INSTALL_SCRIPT names another copy of the script (a file
name in the scripts folder, or an absolute path), which is how the mutations
of the test are tried.

The install is never given the real system: the prefix and the home
directory are below TMPDIR."""
import sys as _s; _s.dont_write_bytecode = True
import os
import re
import shutil
import subprocess
import sys
import tempfile

here = os.path.dirname(os.path.abspath(__file__))
project = os.path.dirname(here)
script = os.environ.get('STRATA_INSTALL_SCRIPT', 'strata-install')
if not os.path.isabs(script):
    script = os.path.join(project, 'scripts', script)
listfile = os.path.join(project, 'scripts', 'prereqs.list')
build = os.environ.get('STRATA_BUILD_DIR', '')

HEAD = ('Optional programs, files and libraries that Strata can use '
        '(Debian')
LAST_MISSING = ('If it fails (404, or a package not found), run sudo apt-get '
                'update first.')
LAST_FINE = ('Nothing is missing: every program that Strata can use is '
             'there.')
BASICS = ('uniq expr od comm fold stat getconf perl bash sh yes cp tail cat '
          'awk mawk gawk ls grep head chmod mktemp install dirname basename '
          'rm rmdir mkdir tr sed readlink sort env ldd tar gzip xz zstd '
          'uname id ln mv touch date true false test sleep wc cut find '
          'xargs printf tee').split()

fails = 0


def check(name, ok, detail=''):
    global fails
    if ok:
        print('ok   %s' % name)
    else:
        fails += 1
        print('FAIL %s' % name)
        if detail:
            print(detail)


if os.getuid() == 0:
    print('installdoctor: skipped: the test must run as an ordinary user')
    sys.exit(0)

if not build or not os.path.isdir(build):
    print('installdoctor: STRATA_BUILD_DIR must name the build directory')
    sys.exit(2)

tmp = tempfile.mkdtemp(prefix='idoc.', dir=os.environ.get('TMPDIR') or '/tmp')
count = [0]


def list_items():
    """The lines of the list that the test uses: the programs and the files,
    not the folders and the libraries."""
    out = []
    with open(listfile) as f:
        for line in f:
            kind = line.split('|')[0]
            if kind in ('prog', 'oneof', 'tex'):
                out.append(line)
    return out


def machine(programs, missing_tex=(), listpath=None):
    """A home directory, a PATH of the basic tools and a stub of apt-get, and
    a folder of the programs that are there for the doctor.  Every program
    of the list is there except those not named in programs.  The stub of
    kpsewhich knows every file except those named in missing_tex.  Returns
    the environment."""
    count[0] += 1
    top = os.path.join(tmp, 'm%d' % count[0])
    bindir = os.path.join(top, 'bin')
    progdir = os.path.join(top, 'progs')
    hm = os.path.join(top, 'home')
    for d in (bindir, progdir, hm, os.path.join(top, 'tmp')):
        os.makedirs(d)
    for n in BASICS:
        src = shutil.which(n)
        if src is not None:
            os.symlink(src, os.path.join(bindir, n))
    with open(os.path.join(bindir, 'apt-get'), 'w') as f:
        f.write('#!/bin/sh\nexit 0\n')
    os.chmod(os.path.join(bindir, 'apt-get'), 0o755)
    for n in programs:
        path = os.path.join(progdir, n)
        if n == 'kpsewhich':
            text = ('#!/bin/sh\nfor f in "$@"; do\ncase "$f" in\n%s) ;;\n'
                    '*) echo "/x/$f" ;;\nesac\ndone\nexit 0\n' %
                    '|'.join(missing_tex if missing_tex else ['none.none']))
        else:
            text = '#!/bin/sh\nexit 0\n'
        with open(path, 'w') as f:
            f.write(text)
        os.chmod(path, 0o755)
    shortlist = os.path.join(top, 'prereqs.list')
    with open(shortlist, 'w') as f:
        f.write(''.join(list_items()))
    # The machine that is stood in for is one with apt.
    return {'PATH': bindir, 'HOME': hm, 'LANG': 'C',
            'STRATA_TEST_PLATFORM': 'linux',
            'TMPDIR': os.path.join(top, 'tmp'),
            'STRATA_PROGRAM_DIRS': progdir,
            'STRATA_PREREQS': listpath or shortlist}


def program_names():
    """Every program that the list names (the first of the alternatives)."""
    names = []
    for line in list_items():
        kind, name = line.split('|')[:2]
        if kind == 'prog':
            names.append(name)
        elif kind == 'oneof':
            names.append(name.split('/')[0])
    return names


def install(env, args=()):
    r = subprocess.run([script, '--build-dir', build] + list(args), env=env,
                       cwd=tmp, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=600)
    return r.returncode, r.stdout.decode('utf-8', 'replace')


def after_head(out):
    """The text from the heading of the report to the end, or None."""
    i = out.find(HEAD)
    return None if i < 0 else out[i:]


# ---- the list ---------------------------------------------------------------
text = open(listfile).read()
check('list: pdfinfo is named, with poppler-utils',
      re.search(r'^prog\|pdfinfo\|poppler-utils\|', text, re.M) is not None)
check('list: standalone.cls is named, with texlive-latex-extra',
      re.search(r'^tex\|standalone\.cls\|texlive-latex-extra\|', text,
                re.M) is not None)

# ---- every program missing --------------------------------------------------
env = machine([])
st, out = install(env)
rep = after_head(out)
check('missing: the install of an ordinary user is made, status 0',
      st == 0 and os.path.isfile(os.path.join(env['HOME'], 'usr', 'bin',
                                              'stred')), out[-400:])
check('missing: the report is the last output: it starts with its heading '
      'and ends with the command of an administrator',
      rep is not None and out.rstrip().endswith(LAST_MISSING), out[-500:])
check('missing: the install prints nothing after the heading of the report',
      rep is not None and 'Installed' not in rep and
      'strata-install:' not in rep, rep)
flat = ' '.join((rep or '').split())
for name, package, lost in (
        ('pdflatex', 'texlive-latex-base', 'printing to a PDF file'),
        ('latex', 'texlive-latex-base', 'equations and LaTeX markers as '
         'images'),
        ('dvipng', 'dvipng', 'equations as images in the window version'),
        ('pdftoppm', 'poppler-utils', 'LaTeX markers'),
        ('pdfinfo', 'poppler-utils', 'pictures of LaTeX markers'),
        ('standalone.cls', 'texlive-latex-extra', 'equations and LaTeX '
         'markers as images')):
    check('missing: the report names %s with %s and what is lost' %
          (name, package), ('MISSING %s' % name) in flat and
          ('package: %s' % package) in flat.partition(
              'MISSING %s' % name)[2] and lost in flat.partition(
              'MISSING %s' % name)[2], flat[:300])
check('missing: the report gives the command of an administrator with '
      'texlive-latex-extra and poppler-utils', 'sudo apt-get install '
      '--no-install-recommends' in flat and 'texlive-latex-extra' in
      flat.partition('sudo apt-get install')[2] and 'poppler-utils' in
      flat.partition('sudo apt-get install')[2], flat[-400:])
check('missing: the older warning of the install is not printed',
      'Optional programs are missing:' not in out)

# ---- the TeX programs are there and one LaTeX file is missing ---------------
env = machine(program_names(), missing_tex=['standalone.cls'])
st, out = install(env)
rep = after_head(out)
flat = ' '.join((rep or '').split())
check('file: with the programs there and standalone.cls missing the install '
      'is made, status 0, and the report is the last output',
      st == 0 and rep is not None and out.rstrip().endswith(LAST_MISSING),
      out[-500:])
check('file: the report names standalone.cls and texlive-latex-extra and no '
      'program', 'MISSING standalone.cls' in flat and
      'package: texlive-latex-extra' in flat and
      'MISSING pdflatex' not in flat and 'MISSING dvipng' not in flat and
      'MISSING pdftoppm' not in flat and 'MISSING pdfinfo' not in flat and
      '1 item(s) are missing' in flat, flat[:400])

# ---- nothing is missing -----------------------------------------------------
env = machine(program_names())
st, out = install(env)
check('fine: with nothing missing the install is made, status 0, and the '
      'last output is the one line that says so',
      st == 0 and out.rstrip().endswith(LAST_FINE) and
      'MISSING' not in out, out[-500:])
check('fine: the older warning of the install is not printed',
      'Optional programs are missing:' not in out, out[-500:])
st, out = install(env, ['--quiet'])
check('fine: with --quiet the report of a machine with nothing missing is '
      'not printed', st == 0 and HEAD not in out and LAST_FINE not in out,
      out[-300:])
env = machine([])
st, out = install(env, ['--quiet'])
check('quiet: with --quiet the report of a machine with something missing '
      'is printed, status 0', st == 0 and HEAD in out and
      out.rstrip().endswith(LAST_MISSING), out[-300:])

# ---- the doctor cannot run --------------------------------------------------
env = machine(program_names(), listpath=os.path.join(tmp, 'no-such-list'))
st, out = install(env)
check('broken: a doctor that cannot read its list is reported with its '
      'status, and the status of the install stays 0',
      st == 0 and 'strata-doctor could not list the missing programs '
      '(status 2)' in out and os.path.isfile(
          os.path.join(env['HOME'], 'usr', 'bin', 'stred')), out[-500:])

# ---- no report is asked for -------------------------------------------------
env = machine([])
st, out = install(env, ['--no-prereqs'])
check('options: --no-prereqs prints no report, status 0',
      st == 0 and HEAD not in out and 'MISSING' not in out, out[-300:])
st, out = install(env, ['--dry-run'])
check('options: --dry-run prints no report, status 0',
      st == 0 and HEAD not in out and 'MISSING' not in out, out[-300:])

shutil.rmtree(tmp, ignore_errors=True)
print('installdoctor: %d failures' % fails)
sys.exit(1 if fails else 0)
