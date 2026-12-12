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

"""Test of scripts/strata-release-images with stand-in builders.

    python3 -I -B tests/releaseimages.py

The test makes a small repository with an annotated tag, and a stand-in
builder that writes the three files of an image.  The targets are local:
the command that reaches a builder is "bash -s", so no computer of the farm
is needed.  An image is named by its id, OS-OSVERSION-ARCH (for example
ubuntu-26.04-x86_64), which the builder makes and the tool reads from the
names of the files.  It checks a complete run of four targets, two targets
of one OS with two versions, a target that cannot be reached, the option
--allow-missing, a damaged checksum, files of another OS, the old name that
ends in the OS only, a build that does not end, no files, the tag (missing,
made with --make-tag, made twice), the dry run, an output folder that is not
empty, and faults in the file of targets.
"""
import sys as _s; _s.dont_write_bytecode = True
import os
import shutil
import subprocess
import sys
import tempfile

here = os.path.dirname(os.path.abspath(__file__))
tool = os.path.join(os.path.dirname(here), 'scripts',
                    'strata-release-images')
SYSTEMS = ('ubuntu', 'freebsd', 'netbsd', 'openbsd')
IDS = {'ubuntu': 'ubuntu-26.04-x86_64', 'freebsd': 'freebsd-15.0-amd64',
       'netbsd': 'netbsd-11.1-amd64', 'openbsd': 'openbsd-8.0-amd64'}
VERSION = '9.9.0'
fails = 0
tmp = tempfile.mkdtemp(prefix='relimg')

STUB = '''import hashlib, io, os, sys, tarfile, time
version, system, mode, out = sys.argv[1:5]
ids = {'ubuntu': 'ubuntu-26.04-x86_64', 'freebsd': 'freebsd-15.0-amd64',
       'netbsd': 'netbsd-11.1-amd64', 'openbsd': 'openbsd-8.0-amd64'}
os.makedirs(out, exist_ok=True)
if mode == 'hang':
    time.sleep(60)
if mode == 'nofiles':
    sys.exit(0)
image = ids[system]
if mode == 'othername':
    image = ids['openbsd' if system != 'openbsd' else 'ubuntu']
if mode == 'oldname':
    image = system if system != 'ubuntu' else 'linux'
if mode.startswith('id:'):
    image = mode[3:]
system = image
name = 'strata-%s-%s' % (version, system)
text = ('Install %s.tar.xz.\\n' % name).encode()
path = os.path.join(out, name + '.tar.xz')
with tarfile.open(path, 'w:xz') as tf:
    for rel, data in (('INSTALL-%s.txt' % system, text),
                      ('payload/share/strata/doc/a.doc', b'doc'),
                      ('payload/share/strata/pdf/a.pdf', b'pdf')):
        info = tarfile.TarInfo(name + '/' + rel)
        info.size = len(data)
        tf.addfile(info, io.BytesIO(data))
digest = hashlib.sha256(open(path, 'rb').read()).hexdigest()
if mode == 'badsum':
    digest = '0' * 64
open(path + '.sha256', 'w').write('%s  %s.tar.xz\\n' % (digest, name))
open(os.path.join(out, 'INSTALL-%s.txt' % system), 'wb').write(text)
'''


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name +
          ('' if cond else '\n' + str(extra)))
    fails += 0 if cond else 1


def sh(*cmd, cwd=None):
    env = dict(os.environ, GIT_AUTHOR_NAME='Test',
               GIT_AUTHOR_EMAIL='test@example.invalid',
               GIT_COMMITTER_NAME='Test',
               GIT_COMMITTER_EMAIL='test@example.invalid')
    r = subprocess.run(list(cmd), cwd=cwd, capture_output=True, text=True,
                       env=env, timeout=120)

    if r.returncode != 0:
        raise RuntimeError('%s: %s' % (cmd, r.stderr))

    return r.stdout


def make_repo(name, tag):
    """A repository with the stand-in builder, and the tag when asked."""
    repo = os.path.join(tmp, name)
    os.makedirs(os.path.join(repo, 'scripts'))
    sh('git', 'init', '-q', repo)

    with open(os.path.join(repo, 'scripts', 'setup'), 'w') as f:
        f.write(': # A stand-in for scripts/setup.\n')

    with open(os.path.join(repo, 'scripts', 'stubbuilder.py'), 'w') as f:
        f.write(STUB)

    sh('git', 'add', '.', cwd=repo)
    sh('git', 'commit', '-q', '-m', 'A stand-in tree', cwd=repo)

    if tag:
        sh('git', 'tag', '-a', 'v' + VERSION, '-m', 'Strata 9.9.0 (release 9)',
           cwd=repo)

    return repo


def targets_file(name, modes, run='bash -s', extra=''):
    """A file of targets; modes maps a system to the mode of its builder."""
    path = os.path.join(tmp, name + '.targets')
    lines = ['# The targets of the test.', '']

    pairs = list(modes.items()) if isinstance(modes, dict) else modes

    for number, (system, mode) in enumerate(pairs):
        wd = os.path.join(tmp, 'w-' + name, '%s-%d' % (system, number))
        lines += ['target ' + system,
                  '  run ' + (run if mode != 'unreachable' else 'false'),
                  '  workdir ' + wd,
                  '  builder python3 scripts/stubbuilder.py @VERSION@ %s %s '
                  '@WORKDIR@/out' % (system, mode), '']

    with open(path, 'w') as f:
        f.write('\n'.join(lines) + extra)

    return path


def run(repo, targets, out, *opts):
    # The tool makes a tag with --make-tag, which needs an identity.
    env = dict(os.environ, GIT_AUTHOR_NAME='Test',
               GIT_AUTHOR_EMAIL='test@example.invalid',
               GIT_COMMITTER_NAME='Test',
               GIT_COMMITTER_EMAIL='test@example.invalid')
    r = subprocess.run([sys.executable, '-I', '-B', tool, VERSION, targets,
                        out, '--repo', repo] + list(opts),
                       capture_output=True, text=True, timeout=300, env=env)
    return r.returncode, r.stdout + r.stderr


def fresh(name):
    d = os.path.join(tmp, name)
    shutil.rmtree(d, ignore_errors=True)
    return d


def listing(path):
    return sorted(os.listdir(path)) if os.path.isdir(path) else []


try:
    repo = make_repo('repo', True)
    tag_before = sh('git', 'rev-parse', 'v' + VERSION, cwd=repo).strip()
    ok4 = {s: 'ok' for s in SYSTEMS}

    # A complete run of the four targets.
    out = fresh('out1')
    st, text = run(repo, targets_file('t1', ok4), out)
    names = listing(out)
    check('four targets: the exit status is 0', st == 0, text)
    check('four targets: 12 files, SHA256SUMS and RELEASE-INDEX.txt',
          len(names) == 14 and 'SHA256SUMS' in names, names)
    check('four targets: the work folder is removed after a success',
          not os.path.exists(out + '.work'), listing(out + '.work'))
    check('four targets: the tag is the object that it was',
          sh('git', 'rev-parse', 'v' + VERSION, cwd=repo).strip() ==
          tag_before)

    # The same run, and the work folder is kept with --keep.
    out = fresh('out2')
    st, text = run(repo, targets_file('t2', ok4), out, '--keep')
    check('--keep: the work folder with the logs stays',
          st == 0 and os.path.isdir(os.path.join(out + '.work', 'logs')),
          text)

    # A system that is not in the file is left out and is told.
    out = fresh('out3')
    two = {'ubuntu': 'ok', 'freebsd': 'ok'}
    st, text = run(repo, targets_file('t3', two), out)
    check('two targets: exit 0, the others are named as left out',
          st == 0 and 'left out: fedora, rocky, netbsd, openbsd' in text and
          len(listing(out)) == 8, text)

    # Two targets of one OS, with two versions of it, are two images.
    out = fresh('out3b')
    pairs = [('ubuntu', 'ok'), ('ubuntu', 'id:ubuntu-24.04-x86_64'),
             ('freebsd', 'ok'), ('netbsd', 'ok'), ('openbsd', 'ok')]
    st, text = run(repo, targets_file('t3b', pairs), out)
    check('two targets of one OS: both images are collected',
          st == 0 and 'ubuntu-2 ' in text and len(listing(out)) == 17 and
          any('ubuntu-24.04-x86_64' in n for n in listing(out)) and
          any('ubuntu-26.04-x86_64' in n for n in listing(out)), text)

    # A target that cannot be reached: the others are collected.
    out = fresh('out4')
    modes = dict(ok4, netbsd='unreachable')
    st, text = run(repo, targets_file('t4', modes), out)
    names = listing(out)
    check('unreachable target: the exit status is 3', st == 3, text)
    check('unreachable target: the others are collected, this one is not',
          len(names) == 11 and not any('netbsd' in n for n in names), names)
    check('unreachable target: the output names the target and its log',
          'MISSING netbsd' in text and 'netbsd.log' in text, text)
    check('unreachable target: the work folder stays for the logs',
          os.path.isdir(os.path.join(out + '.work', 'logs')))

    # The same, with the system named in --allow-missing.
    out = fresh('out5')
    st, text = run(repo, targets_file('t5', modes), out,
                   '--allow-missing', 'netbsd')
    check('allowed missing: the exit status is 0 and it is told',
          st == 0 and 'netbsd failed and is allowed to' in text, text)

    # A damaged checksum is found for that target only.
    out = fresh('out6')
    st, text = run(repo, targets_file('t6', dict(ok4, openbsd='badsum')), out)
    names = listing(out)
    check('damaged checksum: that image is refused, the others collected',
          st == 3 and 'MISSING openbsd' in text and len(names) == 11, text)

    # Files with the name of another system.
    out = fresh('out7')
    st, text = run(repo, targets_file('t7', dict(ok4, ubuntu='othername')),
                   out)
    check('wrong OS in the name: the image is refused',
          st == 3 and 'MISSING ubuntu' in text and
          'the target is ubuntu but the builder made the image '
          'openbsd-8.0-amd64' in text, text)
    out = fresh('out7b')
    st, text = run(repo, targets_file('t7b', dict(ok4, freebsd='oldname')),
                   out)
    check('the old name without the version: the image is refused',
          st == 3 and 'MISSING freebsd' in text and
          'IMAGEID' in text and len(listing(out)) == 11, text)

    # A builder that returns no files.
    out = fresh('out8')
    st, text = run(repo, targets_file('t8', dict(ok4, freebsd='nofiles')),
                   out)
    check('no files: the target is missing', st == 3 and
          'MISSING freebsd' in text, text)

    # A build that does not end is stopped by its limit.
    out = fresh('out9')
    st, text = run(repo, targets_file('t9', {'ubuntu': 'ok', 'netbsd': 'hang'}),
                   out, '--build-timeout', '3')
    check('a build that does not end: stopped by its limit, others kept',
          st == 3 and 'MISSING netbsd' in text and 'timed out' in text and
          len(listing(out)) == 5, text)

    # No images at all: the run stops and collects nothing.
    out = fresh('out10')
    st, text = run(repo, targets_file('t10', {'ubuntu': 'unreachable'}), out)
    check('no image: exit 1 and nothing is collected',
          st == 1 and not os.path.exists(out) and
          'no image was made' in text, text)

    # The tag.
    repo2 = make_repo('repo2', False)
    out = fresh('out11')
    st, text = run(repo2, targets_file('t11', ok4), out)
    check('no tag: exit 1, the message names the way to make it',
          st == 1 and '--make-tag' in text and not os.path.exists(out),
          text)
    st, text = run(repo2, targets_file('t11', ok4), out, '--make-tag', 'HEAD')
    tagged = sh('git', 'cat-file', '-t', 'v' + VERSION, cwd=repo2).strip()
    check('--make-tag makes an annotated tag and the run is complete',
          st == 0 and tagged == 'tag' and len(listing(out)) == 14, text)
    out = fresh('out12')
    st, text = run(repo2, targets_file('t12', ok4), out, '--make-tag', 'HEAD')
    check('--make-tag refuses a tag that exists', st == 1 and
          'exists already' in text and not os.path.exists(out), text)

    # The dry run runs nothing.
    out = fresh('out13')
    marker = os.path.join(tmp, 'w-t13')
    st, text = run(repo, targets_file('t13', ok4), out, '--dry-run')
    check('dry run: exit 0, nothing made, no builder started',
          st == 0 and 'dry run' in text and not os.path.exists(out) and
          not os.path.exists(out + '.work') and
          not os.path.exists(marker), text)

    # An output folder that is not empty.
    out = fresh('out14')
    os.makedirs(out)
    open(os.path.join(out, 'x'), 'w').close()
    st, text = run(repo, targets_file('t14', ok4), out)
    check('output folder not empty: exit 1', st == 1 and
          'not an empty folder' in text, text)

    # Faults in the file of targets.
    out = fresh('out15')

    def bad(label, content, message):
        path = os.path.join(tmp, 'bad.targets')

        with open(path, 'w') as f:
            f.write(content)

        st, text = run(repo, path, out)
        check('file of targets: %s' % label,
              st == 1 and message in text and not os.path.exists(out), text)

    bad('unknown OS', 'target solaris\n', 'must be one of')
    bad('the old name linux is not an OS', 'target linux\n', 'must be one of')
    bad('unknown key', 'target ubuntu\n  colour red\n', 'unknown key')
    bad('no run line', 'target ubuntu\n  workdir /x\n', 'no run line')
    bad('no workdir line', 'target ubuntu\n  run bash -s\n',
        'no workdir line')
    bad('relative workdir', 'target ubuntu\n  run bash -s\n  workdir x\n',
        'absolute path')
    bad('a key before a target', '  run bash -s\n', 'before the first target')
    bad('an empty file', '# nothing\n', 'names no target')

    # Wrong use.
    r = subprocess.run([sys.executable, '-I', '-B', tool, 'x', 'y', 'z'],
                       capture_output=True, text=True, timeout=60)
    check('a version that is not X.Y.0: exit 2', r.returncode == 2,
          r.stderr)
    r = subprocess.run([sys.executable, '-I', '-B', tool, VERSION],
                       capture_output=True, text=True, timeout=60)
    check('missing arguments: exit 2', r.returncode == 2, r.stdout)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

if fails != 0:
    print('releaseimages: %d failure(s)' % fails)
    sys.exit(1)

print('releaseimages: all passed')
