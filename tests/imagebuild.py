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

"""Test of scripts/strata-image, the builder of one system's install image.

    python3 -I -B tests/imagebuild.py

The test makes a small git repository that holds the scripts of the tool, the
platform files of the project, and stand-ins for the programs that the tool
calls (check-tools, setup, strata-release), and checks the tool in it: the
usage, the refusals (no version, a wrong version, no tag, a tag that is not
annotated, the tools missing, an output folder that is not empty, a build
root that exists), the dry run that changes nothing, the build that works
(the three files in the output folder, the build root removed), the build
that fails (the build root stays, nothing in the output folder), and a
checksum that does not match.  No build of Strata is made.
"""
import sys as _s; _s.dont_write_bytecode = True
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
scripts = os.path.join(root, 'scripts')
VERSION = '2.2.0'
fails = 0
tmp = tempfile.mkdtemp(prefix='imgbuild')
env = dict(os.environ, GIT_CONFIG_GLOBAL='/dev/null',
           GIT_CONFIG_SYSTEM='/dev/null',
           GIT_AUTHOR_NAME='Test', GIT_AUTHOR_EMAIL='test@example.invalid',
           GIT_COMMITTER_NAME='Test',
           GIT_COMMITTER_EMAIL='test@example.invalid')

CHECK_TOOLS_OK = '#!/bin/bash\nexit 0\n'
CHECK_TOOLS_MISSING = ('#!/bin/bash\necho "missing: gmake (package gmake)"\n'
                       'exit 1\n')
SETUP = '# A stand-in: the build root is the third argument.\n' \
        'export STRATA_BUILD_ROOT="${3}"\n'
# The stand-in of strata-release makes the three files of the image.  Its
# behavior is chosen by the file mode of its text: see make_release().
RELEASE_OK = r'''#!/bin/bash
set -o nounset
version="${1}"
system="$("${BASH}" "$(dirname "${0}")/platform/name")"
image="$("${BASH}" "$(dirname "${0}")/platform/image-id")"
out="${STRATA_BUILD_ROOT}/release"
name="strata-${version}-${image}"
mkdir -p "${out}"
printf 'payload of %s\n' "${name}" > "${out}/${name}.tar.xz"
{ . "$(dirname "${0}")/platform/${system}.sh"
  cd "${out}" && platform_sha256sum "${name}.tar.xz"; } \
    > "${out}/${name}.tar.xz.sha256"
printf 'Install %s.\n' "${name}" > "${out}/INSTALL-${image}.txt"
exit 0
'''
RELEASE_FAIL = '#!/bin/bash\necho "the build failed (stand-in)" >&2\nexit 1\n'
RELEASE_BADSUM = RELEASE_OK.replace(
    '> "${out}/${name}.tar.xz.sha256"',
    '| sed -e "s/^./0/" > "${out}/${name}.tar.xz.sha256"')


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name +
          ('' if cond else '\n' + str(extra)))
    fails += 0 if cond else 1


def run(cmd, cwd, timeout=120):
    r = subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True,
                       timeout=timeout)
    return r.returncode, r.stdout + r.stderr


def git(project, *args):
    r = subprocess.run(('git', '-C', project) + args, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       universal_newlines=True, timeout=60)
    assert r.returncode == 0, r.stdout


def put(path, text):
    with open(path, 'w') as f:
        f.write(text)

    os.chmod(path, 0o755)


def make_project(name, tools=CHECK_TOOLS_OK, release=RELEASE_OK,
                 tag='annotated'):
    """A repository with the tool, the platform files and the stand-ins."""
    project = os.path.join(tmp, name)
    sdir = os.path.join(project, 'scripts')
    os.makedirs(sdir)
    shutil.copy(os.path.join(scripts, 'strata-image'), sdir)
    shutil.copytree(os.path.join(scripts, 'platform'),
                    os.path.join(sdir, 'platform'))
    put(os.path.join(sdir, 'check-tools'), tools)
    put(os.path.join(sdir, 'setup'), SETUP)
    put(os.path.join(sdir, 'strata-release'), release)
    git(project, 'init', '-q')
    git(project, 'add', '-A')
    git(project, 'commit', '-q', '-m', 'The stand-in project')

    if tag == 'annotated':
        git(project, 'tag', '-a', 'v' + VERSION, '-m', 'Strata ' + VERSION)
    elif tag == 'light':
        git(project, 'tag', 'v' + VERSION)

    return project


def tool(project, *args, cwd=None):
    return run(['bash', os.path.join(project, 'scripts', 'strata-image')] +
               list(args), cwd or tmp)


def image_id():
    """The image id of this machine; on a system that has no install text
    (a Debian, for example) one is made up and named to the tools by the
    variable that the tests may set."""
    code, out = run(['bash', os.path.join(scripts, 'platform', 'image-id')],
                    tmp)

    if code == 0:
        return out.strip()

    made_up = 'ubuntu-26.04-x86_64'
    env['STRATA_TEST_IMAGE_ID'] = made_up
    return made_up


def sha256_of(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


try:
    system = image_id()
    name = 'strata-%s-%s' % (VERSION, system)

    p = make_project('p-usage')
    code, out = tool(p, '--help')
    check('--help prints the usage and ends with 0',
          code == 0 and 'usage: bash scripts/strata-image' in out, out)
    check('--help names the form of the image id',
          'IMAGEID' in out and 'freebsd-15.0-amd64' in out, out)

    code, out = tool(p)
    check('no version: refused, nothing built',
          code != 0 and 'no version given' in out, out)
    code, out = tool(p, '2.2')
    check('a version that is not X.Y.0 is refused',
          code != 0 and 'X.Y.0' in out, out)
    code, out = tool(p, VERSION, '--jobs', '0')
    check('zero jobs are refused', code != 0 and 'jobs' in out, out)
    code, out = tool(p, VERSION, '--bogus')
    check('an unknown option is refused',
          code != 0 and 'unknown option' in out, out)
    code, out = tool(p, VERSION, '2.3.0')
    check('two versions are refused',
          code != 0 and 'more than one version' in out, out)

    p = make_project('p-notag', tag='none')
    code, out = tool(p, VERSION)
    check('no tag: refused with the way to make the clone',
          code != 0 and 'does not exist' in out and
          'git clone --branch' in out, out)

    p = make_project('p-light', tag='light')
    code, out = tool(p, VERSION)
    check('a tag that is not annotated is refused',
          code != 0 and 'not an annotated tag' in out, out)

    p = make_project('p-tools', tools=CHECK_TOOLS_MISSING)
    out_dir = os.path.join(tmp, 'o-tools')
    code, out = tool(p, VERSION, '--out', out_dir)
    check('tools missing: the report is shown and nothing is built',
          code != 0 and 'missing: gmake' in out and
          not os.path.exists(out_dir), out)

    p = make_project('p-dry')
    out_dir = os.path.join(tmp, 'o-dry')
    root_dir = os.path.join(tmp, 'r-dry')
    code, out = tool(p, VERSION, '--out', out_dir, '--root', root_dir,
                     '--dry-run')
    check('--dry-run ends with 0 and says so',
          code == 0 and 'dry run' in out, out)
    check('--dry-run makes neither the output folder nor the build root',
          not os.path.exists(out_dir) and not os.path.exists(root_dir))

    # A system that has no install text makes no image.
    p = make_project('p-debian')
    fake = os.path.join(tmp, 'os-release-debian')
    put(fake, 'ID=debian\nVERSION_ID="13"\n')
    saved = dict(env)
    env.pop('STRATA_TEST_IMAGE_ID', None)
    env['STRATA_TEST_UNAME_S'] = 'Linux'
    env['STRATA_TEST_OS_RELEASE'] = fake
    code, out = tool(p, VERSION, '--out', os.path.join(tmp, 'o-debian'))
    env.clear()
    env.update(saved)
    check('a system without an install text is refused with the list',
          code != 0 and 'no image id' in out and 'debian' in out and
          not os.path.exists(os.path.join(tmp, 'o-debian')), out)

    p = make_project('p-ok')
    out_dir = os.path.join(tmp, 'o-ok')
    root_dir = os.path.join(tmp, 'r-ok')
    code, out = tool(p, VERSION, '--out', out_dir, '--root', root_dir)
    check('a good build ends with 0', code == 0, out)
    files = sorted(os.listdir(out_dir)) if os.path.isdir(out_dir) else []
    check('the output folder holds the three files of this image only',
          files == sorted([name + '.tar.xz', name + '.tar.xz.sha256',
                           'INSTALL-%s.txt' % system]), files)
    check('the build root is removed after a good build',
          not os.path.exists(root_dir))
    lines = out.strip().splitlines()
    tail = dict(l.split(': ', 1) for l in lines[-6:] if ': ' in l)
    check('the last lines name the folder, the three files, the sum and '
          'the system',
          tail.get('image-dir') == out_dir and
          tail.get('system') == system and
          tail.get('tarball') == os.path.join(out_dir, name + '.tar.xz') and
          tail.get('install') == os.path.join(out_dir,
                                              'INSTALL-%s.txt' % system) and
          tail.get('sha256') == sha256_of(os.path.join(out_dir,
                                                       name + '.tar.xz')),
          out)

    code, out = tool(p, VERSION, '--out', out_dir, '--root', root_dir)
    check('an output folder that is not empty is refused',
          code != 0 and 'is not empty' in out, out)

    os.makedirs(os.path.join(tmp, 'r-exists'))
    code, out = tool(p, VERSION, '--out', os.path.join(tmp, 'o-x'),
                     '--root', os.path.join(tmp, 'r-exists'))
    check('a build root that exists is refused',
          code != 0 and 'exists' in out, out)

    code, out = tool(p, VERSION, '--out', os.path.join(tmp, 'o-y'),
                     '--root', os.path.join(p, 'build-in-clone'))
    check('a build root inside the clone is refused',
          code != 0 and 'inside the clone' in out, out)

    p = make_project('p-fail', release=RELEASE_FAIL)
    out_dir = os.path.join(tmp, 'o-fail')
    root_dir = os.path.join(tmp, 'r-fail')
    code, out = tool(p, VERSION, '--out', out_dir, '--root', root_dir)
    check('a failed build ends with an error and names the log',
          code != 0 and 'strata-release failed' in out, out)
    check('a failed build leaves the build root and no output folder',
          os.path.isdir(root_dir) and not os.path.exists(out_dir))

    p = make_project('p-sum', release=RELEASE_BADSUM)
    out_dir = os.path.join(tmp, 'o-sum')
    root_dir = os.path.join(tmp, 'r-sum')
    code, out = tool(p, VERSION, '--out', out_dir, '--root', root_dir)
    check('a checksum that does not match is refused',
          code != 0 and 'does not match' in out, out)
    check('a checksum that does not match leaves no output folder',
          not os.path.exists(out_dir))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('imagebuild: %d failure(s)' % fails)
sys.exit(1 if fails else 0)
