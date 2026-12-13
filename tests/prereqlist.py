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

"""The list of the optional programs (scripts/prereqs.list), the utility
that reports what is missing (scripts/strata-doctor) and the check of the
install script (strata-install --check) agree.

    python3 -I -B tests/prereqlist.py

The utility is run with STRATA_PROGRAM_DIRS naming a folder of stand-in
programs, so that the result does not depend on what the machine has, and
with a list in which the folder of the thesaurus is a folder of the test.
The test checks that:

  - with every stand-in present nothing is missing and the status is 0;
  - each program that is taken away is reported, once, with its package,
    the feature that is lost and the apt command, and the status is 1;
  - a LaTeX file that kpsewhich does not find is reported; with no
    kpsewhich every LaTeX file is reported;
  - one of aspell and hunspell is enough for the spell check, and with
    neither the packages hunspell and hunspell-en-us are named;
  - an unknown option and a missing list give status 2;
  - no line of the output is longer than 80 columns;
  - the install script names the same packages as the list, for the same
    machine with nothing on it, and every package that its install plan names
    for is a package of the list;
  - a row that is removed from the list is not reported by either script.

The variables STRATA_DOCTOR_SCRIPT and STRATA_INSTALL_SCRIPT name other copies
of the scripts (a file name in the scripts folder, or an absolute path), which
is how the mutations of the test are tried."""
import sys as _s; _s.dont_write_bytecode = True
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostsys

here = os.path.dirname(os.path.abspath(__file__))
tree = os.path.dirname(here)
scripts = os.path.join(tree, 'scripts')


def named(var, default):
    """The path of a script, from the variable or the default name."""
    v = os.environ.get(var, default)
    return v if os.path.isabs(v) else os.path.join(scripts, v)


doctor = named('STRATA_DOCTOR_SCRIPT', 'strata-doctor')
install = named('STRATA_INSTALL_SCRIPT', 'strata-install')
listfile = hostsys.PREREQS
install_command = hostsys.value('platform_install_command')
# The command without sudo, as it can follow on a line of its own.
install_command = install_command.replace('sudo ', '', 1)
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


def rows(path):
    """The items of a list file: (kind, name, packages, feature)."""
    out = []
    with open(path) as f:
        for ln in f:
            ln = ln.rstrip('\n')
            if ln == '' or ln.startswith('#'):
                continue
            out.append(tuple(ln.split('|')))
    return out


def run(cmd, env, timeout=120):
    """Run a command; return (status, output of both streams)."""
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       env=env, timeout=timeout)
    return r.returncode, r.stdout.decode('utf-8', 'replace')


tmp = tempfile.mkdtemp(prefix='pl.', dir=os.environ.get('TMPDIR') or '/tmp')
items = rows(listfile)
thes = os.path.join(tmp, 'mythes')
thes_row = [i for i in items if i[0] == 'dir'][0]
os.makedirs(thes)
mylist = os.path.join(tmp, 'prereqs.list')
with open(listfile) as f, open(mylist, 'w') as g:
    text = f.read().replace(thes_row[1], thes)
    # The other folders of the list (the fonts of the Red Hat family) are
    # stand-ins that are there.
    for k, row in enumerate([i for i in items if i[0] == 'dir'][1:]):
        other = os.path.join(tmp, 'other%d' % k)
        os.makedirs(other)
        text = text.replace(row[1], other)
    g.write(text)
progs = []
for kind, name, pk, what in items:
    if kind == 'prog':
        progs.append(name)
    elif kind == 'oneof':
        progs.extend(name.split('/'))
texfiles = [n for k, n, p, w in items if k == 'tex']


def stand_ins(dirname, skip=(), tex=None):
    """A folder with an executable stand-in for every program of the list.
    The stand-in kpsewhich prints a path for every LaTeX file that is in tex
    (all of them when tex is None) and nothing for the others."""
    d = os.path.join(tmp, dirname)
    os.makedirs(d)
    for n in progs:
        if n in skip:
            continue
        p = os.path.join(d, n)
        with open(p, 'w') as f:
            if n == 'kpsewhich':
                found = texfiles if tex is None else tex
                f.write('#!/bin/sh\ncase " %s " in\n'
                        '  *" $1 "*) echo "/stand-in/$1" ;;\nesac\n' %
                        ' '.join(found))
            else:
                f.write('#!/bin/sh\nexit 0\n')
        os.chmod(p, 0o755)
    return d


def doctor_run(progdir, args=(), lst=None):
    env = {'PATH': os.environ['PATH'], 'LANG': 'C',
           'STRATA_PROGRAM_DIRS': progdir,
           'STRATA_PREREQS': lst or mylist}
    return run(['bash', doctor] + list(args), env)


def joined(out):
    """The output with the continued lines of the install command joined."""
    return re.sub(r' \\\n\s*', ' ', out)


def missing_names(out):
    return re.findall(r'^  MISSING\s+(\S+)$', out, re.M)


# ---- everything present -----------------------------------------------------
full = stand_ins('full')
st, out = doctor_run(full)
check('doctor: with every program present nothing is missing, status 0',
      st == 0 and 'Nothing is missing' in out and not missing_names(out),
      out)

# ---- one program taken away -------------------------------------------------
for kind, name, pk, what in items:
    if kind != 'prog' or name == 'kpsewhich':
        continue
    d = stand_ins('no-' + name, skip=(name,))
    st, out = doctor_run(d)
    got = missing_names(out)
    check('doctor: without %s only %s is reported, with status 1' %
          (name, name), st == 1 and got == [name], out)
    check('doctor: %s is reported with its package and the feature that is '
          'lost' % name, ('package: ' + pk) in out and
          what.split()[0] in out, out)
    check('doctor: the install command names the package of %s' % name,
          re.search(re.escape(install_command) + r'.* ' +
                    re.escape(pk.split()[0]), joined(out)) is not None, out)

# ---- LaTeX files ------------------------------------------------------------
d = stand_ins('no-tikz', tex=[f for f in texfiles if f != 'tikz.sty'])
st, out = doctor_run(d)
check('doctor: a LaTeX file that kpsewhich does not find is reported '
      '(tikz.sty)',
      st == 1 and missing_names(out) == ['tikz.sty'] and
      'package: ' + [i[2] for i in items if i[1] == 'tikz.sty'][0] in out,
      out)
d = stand_ins('no-kpsewhich', skip=('kpsewhich',))
st, out = doctor_run(d)
got = missing_names(out)
check('doctor: with no kpsewhich the program and every LaTeX file are '
      'reported', st == 1 and 'kpsewhich' in got and
      all(t in got for t in texfiles), out)

# ---- the spell check --------------------------------------------------------
d = stand_ins('aspell-only', skip=('hunspell',))
st, out = doctor_run(d)
check('doctor: aspell alone is enough for the spell check',
      st == 0 and not missing_names(out), out)
d = stand_ins('hunspell-only', skip=('aspell',))
st, out = doctor_run(d)
check('doctor: hunspell alone is enough for the spell check',
      st == 0 and not missing_names(out), out)
d = stand_ins('no-speller', skip=('hunspell', 'aspell'))
st, out = doctor_run(d)
speller = [i[2] for i in items if i[0] == 'oneof'][0]
check('doctor: with neither aspell nor hunspell the spell check is reported '
      'with the packages %s' % speller,
      st == 1 and 'package: ' + speller in out and
      re.search(re.escape(install_command) + r'.*' + re.escape(speller),
                joined(out)) is not None, out)

# ---- the thesaurus and the status 2 -----------------------------------------
os.rmdir(thes)
st, out = doctor_run(full)
check('doctor: a missing thesaurus folder is reported',
      st == 1 and 'package: ' + thes_row[2] in out, out)
os.makedirs(thes)
st, out = doctor_run(full, ['--bogus'])
check('doctor: an unknown option gives status 2', st == 2, out)
st, out = doctor_run(full, lst=os.path.join(tmp, 'no-such-list'))
check('doctor: a list that cannot be read gives status 2', st == 2, out)
st, out = doctor_run(full, ['--all'])
check('doctor: --all lists what is present', st == 0 and
      len(re.findall(r'^  present ', out, re.M)) == len(items), out)

# ---- the width --------------------------------------------------------------
d = stand_ins('nothing', skip=progs)
st, out = doctor_run(d)
long = [ln for ln in out.split('\n') if len(ln) > 80]
check('doctor: with nothing present every item is reported, and no line is '
      'longer than 80 columns', st == 1 and not long and
      len(missing_names(out)) ==
      len([i for i in items if i[0] not in ('library', 'dir')]), long[:3])

# ---- a row removed from the list --------------------------------------------
short = os.path.join(tmp, 'short.list')
with open(mylist) as f, open(short, 'w') as g:
    g.write(''.join(ln for ln in f if not ln.startswith('prog|dvipng|')))
st, out = doctor_run(stand_ins('no-dvipng-short', skip=('dvipng',)), lst=short)
check('doctor: a program that is not in the list is not reported',
      st == 0 and 'dvipng' not in out, out)

# ---- the install script -----------------------------------------------------
# The install script is run with a PATH that holds only the tools that the
# script itself uses, so that every item of the list is missing.
tools = os.path.join(tmp, 'tools')
os.makedirs(tools)
for n in ('bash', 'env', 'tr', 'cat', 'id', 'dirname', 'basename', 'mktemp',
          'rm', 'mkdir', 'find', 'sort', 'sed', 'awk', 'install', 'grep',
          'ls', 'cp', 'fold', 'head', 'tail', 'uniq', 'wc', 'readlink',
          'cut', 'ldd', 'date', 'touch', 'chmod'):
    p = shutil.which(n)
    if p:
        os.symlink(p, os.path.join(tools, n))
iscript = os.path.join(tmp, 'iscripts')
os.makedirs(iscript)
shutil.copy(install, os.path.join(iscript, 'strata-install'))
shutil.copytree(os.path.join(scripts, 'platform'),
                os.path.join(iscript, 'platform'))
ilist = os.path.join(iscript, os.path.relpath(listfile, scripts))
shutil.copy(listfile, ilist)
env = {'PATH': tools, 'LANG': 'C', 'HOME': os.path.join(tmp, 'home')}
os.makedirs(env['HOME'])
st, out = run(['bash', os.path.join(iscript, 'strata-install'), '--check'],
              env)
check('install --check: runs with the list next to the script (status 0)',
      st == 0, out)
all_packages = set()
checked_packages = set()
for kind, name, pk, what in items:
    if kind != 'library':
        all_packages.update(pk.split())
    if kind not in ('library', 'dir'):
        checked_packages.update(pk.split())
for p in sorted(checked_packages):
    check('install --check: names the package %s of the list' % p,
          p in out, out[-400:])
for kind, name, pk, what in items:
    if kind in ('prog', 'tex'):
        check('install --check: names %s of the list' % name,
              name in out, out[-400:])

# ---- the install plan names only packages of the list -----------------------
body = open(install).read()
m = re.search(r'function missing_packages\n\{.*?\n\}\n', body, re.S)
asked = set(re.findall(r'echo ([a-z0-9][a-z0-9.+-]*)\n', m.group(0))) if m \
    else set()
m2 = re.search(r'tex_files=\((.*?)\)\n', body, re.S)
texpk = set(re.findall(r':([a-z0-9-]+)', m2.group(1))) if m2 else set()
check('install plan: the packages of the plan were found (%d)' %
      len(asked | texpk), len(asked) > 5 and len(texpk) > 2)
# The plan of the install script by itself is the plan for apt.
apt_packages = set()
for kind, name, pk, what in rows(os.path.join(scripts, 'prereqs.list')):
    if kind != 'library':
        apt_packages.update(pk.split())
check('install plan: every package of the plan is a package of the list',
      (asked | texpk) <= apt_packages, sorted((asked | texpk) -
                                              apt_packages))

# ---- a row removed from the list --------------------------------------------
with open(ilist, 'w') as g:
    with open(listfile) as f:
        g.write(''.join(ln for ln in f if not ln.startswith('prog|dvipng|')))
st, out = run(['bash', os.path.join(iscript, 'strata-install'), '--check'],
              env)
check('install --check: a program that is not in the list is not reported',
      st == 0 and 'dvipng' not in out, out[-300:])

shutil.rmtree(tmp, ignore_errors=True)
print('%d failures' % fails)
sys.exit(1 if fails else 0)
