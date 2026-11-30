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

"""The keys of the commands (worklist W28), through the real Editor in a pty.

  - an environment (the file keys of the settings directory, or the desktop
    that the session names) moves the commands whose keys that environment
    keeps for itself: the table of the keys (stred --fkey-table) has no
    command on a key that never arrives, and the table of docs/KEY-ASSIGN.txt
    is the table that the program makes;
  - Help, Assign Key: the command is chosen, the key is pressed, the box
    shows the key that arrived, and the new key runs the command and the old
    key does not; the key is kept for the next run (the file keys);
  - a key of another command, a reserved key and a key that is not a
    function key are refused or asked about, and nothing changes;
  - Help, Remove Key gives the key as shipped back;
  - Help, Environment changes the environment and keeps it;
  - the hint of a menu entry shows the key that works;
  - Learn ends a recording with its own key, wherever that key is;
  - a damaged file of the keys is ignored line by line.

    STRED=... python3 -I -B tests/keyassign.py
"""
import sys as _s; _s.dont_write_bytecode = True
import os, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tui

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
stred = os.environ.get('STRED', os.path.join(os.environ.get('STRATA_BUILD_DIR',
    ''), 'term', 'stred'))
sample = os.environ.get('DOCSRC', os.path.join(root, 'tests', 'samples'))
helpf = os.environ.get('STRATA_HELP', os.path.join(
    os.environ.get('STRATA_BUILD_DIR', ''), 'strata.hlp'))
fails = 0
tmp = tempfile.mkdtemp()
SUBPROCESS_LIMIT = 600


def check(name, cond, extra=''):
    global fails
    print(('ok   ' if cond else 'FAIL ') + name + ('' if cond else '\n'
        + str(extra)))
    fails += 0 if cond else 1


def new_home(text=None):
    """A settings directory, with a file of the keys when text is given."""
    home = tempfile.mkdtemp(prefix='home', dir=tmp)
    if text is not None:
        with open(os.path.join(home, 'keys'), 'w') as f:
            f.write(text)
    return home


def keys_file(home):
    path = os.path.join(home, 'keys')
    if not os.path.exists(path):
        return ''
    with open(path) as f:
        return f.read()


def doc():
    path = os.path.join(tmp, 'a.doc')
    shutil.copy(os.path.join(sample, 'plan-title-table.doc'), path)
    return path


def run(home, steps, **kw):
    """The screens of a session of the Editor with this settings directory."""
    env = {'STRATA_HOME': home}
    env.update(kw.pop('env', {}))
    return tui.session([stred, '-H', helpf, doc()], steps, env=env, **kw)


def table(home, env=None):
    """The table of the keys that the Editor makes: [(command, key)]."""
    e = dict(os.environ, STRATA_HOME=home)
    e.pop('XDG_CURRENT_DESKTOP', None)
    e.pop('DESKTOP_SESSION', None)
    e['TERM'] = 'xterm'
    e.update(env or {})
    out = subprocess.run([stred, '--fkey-table'], capture_output=True,
        text=True, timeout=SUBPROCESS_LIMIT, env=e).stdout
    return [tuple(l.split('\t')) for l in out.split('\n') if l]


DEFAULT = [('Help', 'F1'), ('Split', 'F2'), ('Copy', 'F3'), ('Cut', 'F4'),
    ('Paste', 'F5'), ('Format', 'F6'), ('Move', 'F7'), ('Table', 'F8'),
    ('Search', 'F9'), ('Menu', 'F12'), ('Learn', 'Ctrl-F1'),
    ('Math', 'Ctrl-F2'), ('Lib Copy', 'Ctrl-F3'), ('Lib Cut', 'Ctrl-F4'),
    ('Lib Paste', 'Ctrl-F5'), ('Case', 'Ctrl-F6'),
    ('Prev Error', 'Ctrl-F7'), ('Next Error', 'Ctrl-F8'),
    ('Search Again', 'Ctrl-F9'), ('Undo', 'Ctrl-F10'),
    ('Redo', 'Ctrl-F11'), ('Marker', 'Ctrl-F12'), ('Append', 'Alt-F2'),
    ('Join', 'Alt-F3'), ('Delete', 'Alt-F4'), ('Overtype', 'Alt-F5'),
    ('Set Attribute', 'Alt-F6'), ('Go To', 'Alt-F7'), ('Border', 'Alt-F8'),
    ('Replace', 'Alt-F9'), ('Marker', 'Alt-F12'), ('Keys', 'Shift-F1'),
    ('Prev Cmnt', 'Shift-F7'), ('Next Cmnt', 'Shift-F8')]


def taken(spec):
    """The keys that an environment keeps: a list of words such as Alt-F4."""
    out = []
    for word in spec.split():
        m = re.match(r'(Ctrl|Alt|Shift)-F(\d+)-F(\d+)$', word)
        if m:
            out += ['%s-F%d' % (m.group(1), n)
                    for n in range(int(m.group(2)), int(m.group(3)) + 1)]
        else:
            out.append(word)
    return out


KEPT = {
    'gnome': taken('Alt-F1 Alt-F2 Alt-F4 Alt-F5 Alt-F6 Alt-F7 Alt-F8 '
                   'Alt-F10'),
    'xfce': taken('Ctrl-F1-F12 Alt-F1 Alt-F2 Alt-F3 Alt-F4 Alt-F6 Alt-F7 '
                  'Alt-F8 Alt-F9 Alt-F10 Alt-F11'),
    'kde': taken('Alt-F2 Alt-F3 Alt-F4 Ctrl-F1 Ctrl-F2 Ctrl-F3 Ctrl-F4 '
                 'Ctrl-F7 Ctrl-F9 Ctrl-F10 Ctrl-F12'),
    'console': taken('Ctrl-F1-F12 Alt-F1-F12 Shift-F1-F10')}


# ---- The environments --------------------------------------------------------
home = new_home()
check('with no file and no desktop every key is as shipped',
      table(home) == DEFAULT, table(home))
for env, kept in sorted(KEPT.items()):
    home = new_home('strata-keys 1\nenvironment = %s\n' % env)
    t = table(home)
    keys = [k for n, k in t]
    check('%s: no command is on a key that %s keeps' % (env, env),
          not [k for k in keys if k in kept], [k for k in keys if k in kept])
    check('%s: every key is the key of one command at most' % env,
          len([k for k in keys if k != 'none']) ==
          len(set(k for k in keys if k != 'none')), keys)
    check('%s: Help is on F1 and Menu on F12 still' % env,
          ('Help', 'F1') in t and ('Menu', 'F12') in t, t)
    check('%s: the commands whose keys arrive stay where they are' % env,
          all(k2 == k or k in kept
              for (n, k), (n2, k2) in zip(DEFAULT, t)), t)
    check('%s: Learn has a key, because a recording ends with it' % env,
          dict(t)['Learn'] != 'none', t)
home = new_home('strata-keys 1\nenvironment = xfce\n')
auto = new_home()
check('auto in a session of xfce is the table of xfce',
      table(auto, {'XDG_CURRENT_DESKTOP': 'XFCE'}) == table(home),
      table(auto, {'XDG_CURRENT_DESKTOP': 'XFCE'}))
check('auto on the Linux console is the table of the console',
      table(auto, {'TERM': 'linux'}) ==
      table(new_home('strata-keys 1\nenvironment = console\n')), '')
check('the environment none turns the desktop off',
      table(new_home('strata-keys 1\nenvironment = none\n'),
            {'XDG_CURRENT_DESKTOP': 'XFCE'}) == DEFAULT, '')

# The table of docs/KEY-ASSIGN.txt is the table that the program makes.
with open(os.path.join(root, 'docs', 'KEY-ASSIGN.txt')) as f:
    words = ' '.join(f.read().split())
missing = []
for env in sorted(KEPT):
    t = table(new_home('strata-keys 1\nenvironment = %s\n' % env))
    for (n, old), (n2, new) in zip(DEFAULT, t):
        if old != new and ('%s %s %s' % (n, old, new)) not in words:
            missing.append((env, n, old, new))
check('docs/KEY-ASSIGN.txt names every key that an environment moves, with '
      'the key that it gets', not missing, missing)

# ---- Assign a key ------------------------------------------------------------
MENU = ['F12'] + ['RIGHT'] * 5 + ['ENTER']          # the Help level
ASSIGN = MENU + ['RIGHT', 'RIGHT', 'ENTER']         # Assign Key
REMOVE = MENU + ['RIGHT', 'RIGHT', 'RIGHT', 'ENTER']
ENVIRONMENT = MENU + ['RIGHT'] * 4 + ['ENTER']
names = [n for n, k in DEFAULT if n not in ('Help', 'Menu')]


def pick(name, nth=0):
    """The steps that go down the list to the command of this name."""
    at = [i for i, n in enumerate(names) if n == name][nth]
    return ['DOWN'] * at + ['ENTER']


home = new_home()
d = run(home, ['C-F6', 'show', 'ESC'] + ASSIGN + ['show'] + pick('Case') +
        ['show', 'S-F2', 'show', 'text:y', 'show'])
case_popup = d[0]


def case_box(screen):
    """Whether the screen has the box of the Case command."""
    return '\u2550 Case \u2550' in screen and 'Capitalize' in screen


check('Ctrl-F6 opens the box of the Case command', case_box(d[0]), d[0])
check('the commands that can have another key are listed, with their keys',
      'Assign a key to' in d[1] and 'Split (F2)' in d[1], d[1])
check('the box is for the key of the command', 'Press the key for Case' in
      d[2], d[2])
check('the box shows the key that arrived and has the question',
      'The key that arrived is Shift-F2. Give it to Case?' in d[3], d[3])
check('after Y the message line shows where the command is',
      'Case is on Shift-F2' in d[4], d[4])
check('the key is kept in the file of the keys',
      keys_file(home).splitlines()[-1:] == ['case = Shift-F2'] and
      'strata-keys 1' in keys_file(home), keys_file(home))
t = table(home)
check('the table has Case on Shift-F2 and nothing on Ctrl-F6',
      ('Case', 'Shift-F2') in t and
      not [1 for n, k in t if k == 'Ctrl-F6'], t)

d = run(home, ['S-F2', 'show', 'ESC', 'C-F6', 'show', 'ESC'])
check('the new key runs the command: the box of Case',
      case_box(d[0]), d[0])
check('the old key does not, and the message line shows where Case is now',
      'Case is on Shift-F2 now' in d[1], d[1])

# A key that is the key of another command is asked about.
home2 = new_home()
d = run(home2, ASSIGN + pick('Case') + ['F2', 'show', 'text:n', 'show'])
check('the key of another command: the box names the other command and what is '
      'lost', 'It is the key of Split' in d[0] and 'Split will have no key' in
      d[0], d[0])
check('after N nothing is assigned', keys_file(home2) == '' and
      'No key was assigned' in d[1], (keys_file(home2), d[1]))
d = run(home2, ASSIGN + pick('Case') + ['F2', 'text:y'] + ['show'])
check('after Y the key goes to the command and the other has none',
      'Case is on F2' in d[0] and 'split = none' in keys_file(home2), d[0])
t = table(home2)
check('the table has Case on F2 and Split without a key',
      ('Case', 'F2') in t and ('Split', 'none') in t, t)
lines = subprocess.run([stred, '--key-list'], capture_output=True,
    text=True, timeout=SUBPROCESS_LIMIT, env=dict(os.environ,
    STRATA_HOME=home2)).stdout.split('\n')
check('the list of the key bindings has a group of the commands without a '
      'key, and Split is in it',
      any('Commands without a key' in l for l in lines) and
      any(l.strip().startswith('Split') for l in lines), lines[:40])
home9 = new_home('strata-keys 1\nsplit = none\ncase = Shift-F2\n')
d = run(home9, ['F2', 'show'])
check('the key as shipped of a command that has no key shows the fact',
      'Split has no key now' in d[0], d[0])

# Keys that are refused.
home3 = new_home()
d = run(home3, ASSIGN + pick('Case') + ['F1', 'show', 'ESC'] + ASSIGN +
        pick('Case') + ['text:x', 'show', 'ESC'] + ASSIGN + pick('Case') +
        ['ESC', 'show'])
check('F1 is refused with the reason', 'F1 cannot be used: F1 is the Help '
      'key of every panel' in d[0], d[0])
check('a key that is not a function key is refused',
      'That is not a function key' in d[1], d[1])
check('Esc ends the step and nothing is assigned',
      'No key was assigned' in d[2] and keys_file(home3) == '', d[2])
d = run(home3, ASSIGN + pick('Case') + ['C-F1', 'show', 'text:n'])
check('the key of Learn is refused: a recording ends with it',
      'which keeps it' in d[0], d[0])

# ---- Remove the key -------------------------------------------------------
d = run(home, REMOVE + ['show', 'ENTER', 'show', 'C-F6', 'show', 'ESC',
                        'S-F2', 'show'])
check('the list holds only the commands that have your key',
      'Give back the key of' in d[0] and 'Case (Shift-F2)' in d[0] and
      'Split (F2)' not in d[0], d[0])
check('the message line shows that Case is on its own key again',
      'Case is on Ctrl-F6' in d[1], d[1])
check('the old key runs the command again', case_box(d[2]), d[2])
check('the file has no line of Case', 'case =' not in keys_file(home),
      keys_file(home))
d = run(new_home(), REMOVE + ['show'])
check('with no key of yours the box states so',
      'You have not taken a key away' in d[0], d[0])

# ---- The environment ------------------------------------------------------
home4 = new_home()
d = run(home4, ENVIRONMENT + ['show', 'DOWN', 'DOWN', 'DOWN', 'ENTER',
                              'show'])
check('the list of the environments names them', 'Automatic: this is none'
      in d[0] and 'Xfce' in d[0] and 'Linux console' in d[0], d[0])
check('the message line shows how many commands are on another key',
      re.search(r'Keys for xfce: \d+ commands? on another key', d[1]), d[1])
check('the file keeps the environment', 'environment = xfce' in
      keys_file(home4), keys_file(home4))
t = dict(table(home4))
check('Case is on the key that the table of xfce gives it', t['Case'] ==
      'Shift-F9', t)
d = run(home4, ['S-F9', 'show', 'ESC', 'C-F6', 'show'])
check('that key runs Case, and Ctrl-F6, which never arrives in xfce, shows '
      'where it went', case_box(d[0]) and 'Case is on Shift-F9 now' in d[1], d)

# ---- The hints, Learn and a damaged file ----------------------------------
home5 = new_home('strata-keys 1\nmath = Shift-F3\n')
d = run(home5, ['F12', 'text:T', 'END', 'LEFT', 'show'])
check('the hint of Math shows the key that works now',
      'arithmetic on the highlighted numbers [Shift-F3]' in d[0], d[0])
d = run(new_home(), ['F12', 'text:T', 'END', 'LEFT', 'show'])
check('the hint of Math shows Ctrl-F2 when nothing is changed',
      'arithmetic on the highlighted numbers [Ctrl-F2]' in d[0], d[0])

home6 = new_home('strata-keys 1\nenvironment = xfce\n')
LEARN = ['F12', 'text:T', 'ENTER', 'RIGHT', 'RIGHT', 'ENTER', 'text:q',
         'INS']
d = run(home6, LEARN + ['show', 'text:xy', 'S-F2', 'A-q', 'show'])
check('Learn names the key that ends the recording: the key of Learn in xfce',
      'Defining Alt-Q: press Shift-F2 to end' in d[0], d[0])
check('that key ends the recording: the macro of Alt-Q types the keys again',
      'xyxy' in d[1], d[1])
d = run(new_home(), LEARN + ['show', 'text:xy', 'C-F1', 'A-q', 'show'])
check('Learn names Ctrl-F1 when nothing is changed, and Ctrl-F1 ends it',
      'Defining Alt-Q: press Ctrl-F1 to end' in d[0] and
      'xyxy' in d[1], d)

home7 = new_home('strata-keys 1\nthis is not a line\ncase = F99\nnothing = F5\n'
                 'math = Shift-F3\n')
d = run(home7, ['S-F3', 'show', 'ESC', 'C-F6', 'show'])
check('a damaged file is used line by line: Math is on Shift-F3 and Case '
      'is on Ctrl-F6', 'Math of' in d[0] and 'Case' in d[1], d)
home8 = new_home('math = Shift-F3\n')
d = run(home8, ['C-F2', 'show'])
check('a file without the version line is not used: Math is on Ctrl-F2',
      'Math of' in d[0], d[0])

shutil.rmtree(tmp, ignore_errors=True)
print('keyassign: %d failure(s)' % fails)
sys.exit(1 if fails else 0)
