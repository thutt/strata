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

"""The counts of the story of the project (worklist W121): the file
tests/storydays.txt, the tool scripts/story-days that writes it and compares
it with a log, and the numbers that tests/storydata.py reads from it.

    python3 -I -B tests/storydays.py

The tool is run on repositories that the test makes, with commits at fixed
dates.  The test checks that:

  - --print gives the commits of each day, those to 19 November and those
    made between midnight and seven, and the root commit;
  - --write and then --check agree (status 0);
  - a file with one number changed is found out of date (status 2) and the
    output names the day;
  - a shallow clone, a repository with another root commit and a repository
    with many commits and another history are not compared (status 3), so a
    clone that is not the history of the story never fails the test;
  - a missing file and a wrong call give status 4;
  - tests/storydata.py reads the numbers from the file that lies beside it:
    a copy with one number changed gives that number;
  - the real file has eleven days and is consistent with itself, and is not
    found out of date by the real repository (status 0 where the history is
    there, 3 elsewhere, never 2).
"""
import sys as _s; _s.dont_write_bytecode = True
import os, shutil, subprocess, sys, tempfile

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.join(here, '..')
tool = os.path.join(root, 'scripts', 'story-days')
fails = 0
tmp = tempfile.mkdtemp(prefix='storydays')


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, **kw)
    return r.returncode, r.stdout + r.stderr


def git(repo, *args, **kw):
    return run(['git', '-C', repo, '-c', 'user.name=t', '-c',
                'user.email=t@example.org'] + list(args), **kw)


def make_repo(name, stamps):
    """A repository with one commit at each of the dates (ISO texts)."""
    repo = os.path.join(tmp, name)
    run(['git', 'init', '-q', repo])

    for i, stamp in enumerate(stamps):
        with open(os.path.join(repo, 'f'), 'w') as f:
            f.write(str(i))

        git(repo, 'add', 'f')
        git(repo, 'commit', '-q', '-m', 'c%d' % i,
            env=dict(os.environ, GIT_AUTHOR_DATE=stamp,
                     GIT_COMMITTER_DATE=stamp))

    return repo


def tool_run(*args):
    return run([sys.executable, '-I', '-B', tool] + list(args))


# Three commits on 8 November (one at night), two on 9 November, one on 19
# November at 03:00, one on 20 November (counted nowhere), one in December.
STAMPS = ['2026-11-08T01:00:00', '2026-11-08T09:00:00', '2026-11-08T23:00:00',
          '2026-11-09T10:00:00', '2026-11-09T11:00:00',
          '2026-11-19T03:00:00', '2026-11-20T10:00:00',
          '2026-12-01T10:00:00']
repo = make_repo('full', STAMPS)
st, out = tool_run('--print', repo)
rows = {l.split()[0] + (' ' + l.split()[1] if l.startswith('day') else ''):
        l.split()[-1] for l in out.split('\n') if l and l[0] != '#'}
check('--print: the commits of 8 and 9 November and of the other days',
      st == 0 and rows.get('day 08') == '3' and rows.get('day 09') == '2' and
      all(rows.get('day %02d' % d) == '0' for d in range(10, 19)), out)
check('--print: 6 commits to 19 November, 2 of them made at night',
      rows.get('to19') == '6' and rows.get('night') == '2', out)
root_hash = git(repo, 'rev-list', '--max-parents=0', 'HEAD')[1].split()[0]
check('--print: the root commit of the history', rows.get('root') ==
      root_hash, (rows, root_hash))
check('--print: no line is longer than 80 columns',
      all(len(l) <= 80 for l in out.split('\n')), out)

# --write and --check.
good = os.path.join(tmp, 'good.txt')
st, out = tool_run('--write', good, repo)
check('--write makes the file', st == 0 and os.path.isfile(good), out)
st, out = tool_run('--check', good, repo)
check('--check: the file written from the log agrees with it', st == 0, out)

bad = os.path.join(tmp, 'bad.txt')
with open(good) as f:
    text = f.read()
with open(bad, 'w') as f:
    f.write(text.replace('day 09 2', 'day 09 3'))
st, out = tool_run('--check', bad, repo)
check('--check: a file with one number changed is out of date (status 2) '
      'and names the day', st == 2 and 'day 09' in out, (st, out))
with open(bad, 'w') as f:
    f.write(text.replace('night 2', 'night 1'))
st, out = tool_run('--check', bad, repo)
check('--check: the number of the night commits is compared too',
      st == 2 and 'night' in out, (st, out))

# A history that is not the one of the file is not compared.
shallow = os.path.join(tmp, 'shallow')
st, out = run(['git', 'clone', '-q', '--depth', '1', 'file://' + repo,
               shallow])
st, out = tool_run('--check', good, shallow)
check('--check: a shallow clone is not compared (status 3)', st == 3,
      (st, out))
other = make_repo('other', ['2026-11-21T10:00:00'] * 12)
st, out = tool_run('--check', good, other)
check('--check: a repository with another root commit is not compared '
      '(status 3), also when it has many commits', st == 3, (st, out))
snap = make_repo('snap', ['2026-11-20T10:00:00'] * 40)
st, out = tool_run('--check', good, snap)
check('--check: a repository of snapshots is not compared (status 3)',
      st == 3, (st, out))

# Errors.
st, out = tool_run('--check', os.path.join(tmp, 'none.txt'), repo)
check('--check: a missing file gives status 4', st == 4, (st, out))
st, out = tool_run('--check')
check('--check with no file is a wrong call (status 4, usage line)',
      st == 4 and 'usage' in out, (st, out))

# storydata.py reads the file beside it.
copy = os.path.join(tmp, 'copy')
os.makedirs(copy)
shutil.copy(os.path.join(here, 'storydata.py'), copy)
with open(os.path.join(here, 'storydays.txt')) as f:
    real = f.read()
with open(os.path.join(copy, 'storydays.txt'), 'w') as f:
    f.write(real.replace('to19 878', 'to19 879'))
st, out = run([sys.executable, '-I', '-B', '-c',
               'import sys; sys.path.insert(0, %r); import storydata as sd; '
               'print(sd.COMMITS_TO_19, sd.COMMITS_NIGHT, len(sd.DAYS))'
               % copy])
check('storydata.py reads the numbers from the file beside it (a copy with '
      'to19 879 gives 879)', st == 0 and out.split()[:1] == ['879'], out)
st, out = run([sys.executable, '-I', '-B', '-c',
               'import sys; sys.path.insert(0, %r); import storydata as sd; '
               'print(sd.COMMITS_TO_19, sd.COMMITS_NIGHT, len(sd.DAYS), '
               'sum(sd.COMMITS))' % here])
check('storydata.py gives the numbers of the real file', st == 0 and
      out.split()[2] == '11' and int(out.split()[0]) >= int(out.split()[3]),
      out)

# The real file and the real repository.
st, out = tool_run('--check', os.path.join(here, 'storydays.txt'), root)
check('the real file is not out of date: status 0 where the history of the '
      'story is, 3 elsewhere (never 2)', st in (0, 3), (st, out))

shutil.rmtree(tmp, True)
print('storydays: %d failures' % fails)
sys.exit(1 if fails else 0)
