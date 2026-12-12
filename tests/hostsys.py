# Copyright (c) 2026 Logic Magicians Software
#
"""What the tests need to know of the system they run on.

The values come from scripts/platform/NAME.sh, which is the one place for
what differs between the systems.  No test asks the system itself.
"""

import atexit
import os
import shutil
import subprocess
import tempfile

_project = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_platform = os.path.join(_project, 'scripts', 'platform')


def _ask(text):
    command = '. "%s/$(bash "%s/name").sh" && %s' % (_platform, _platform,
                                                     text)
    return subprocess.run(['bash', '-c', command], capture_output=True,
                          text=True, check=True,
                          timeout=30).stdout.rstrip('\n')


def bind_log_socket(sock, name):
    """Binds a datagram socket that stands in for the log of str, and returns
    the value for STRATA_LOG_SOCKET.  A name in the abstract namespace is used
    where the system has one, and a file in a short folder elsewhere."""
    try:
        sock.bind('\0' + name)

        return '@' + name
    except FileNotFoundError:
        pass

    base = tempfile.gettempdir()

    if len(base) + len(name) > 80:
        base = '/tmp'

    folder = tempfile.mkdtemp(prefix='s', dir=base)
    atexit.register(shutil.rmtree, folder, True)
    path = os.path.join(folder, name)
    sock.bind(path)

    return path


def memory(pid):
    """The peak and the present resident memory of a process in kilobytes,
    under the names VmHWM and VmRSS.  Where the system does not give the
    peak, only the present value is returned."""
    status = '/proc/%d/status' % pid
    out = {}

    if os.path.exists(status):
        with open(status) as f:
            for line in f:
                if line.startswith(('VmHWM:', 'VmRSS:')):
                    out[line.split(':')[0]] = int(line.split()[1])
    else:
        r = subprocess.run(['/bin/ps', '-o', 'rss=', '-p', str(pid)],
                           capture_output=True, text=True, check=True,
                           timeout=30)
        out['VmRSS'] = int(r.stdout)

    return out


def process(pid):
    """The state letter, the parent, the process group and the name of a
    process, or None when there is no such process.  A process that has
    slept for long (I on FreeBSD) is given as sleeping (S)."""
    if not os.path.isdir('/proc/self'):
        return processes().get(pid)

    try:
        with open('/proc/%d/stat' % pid) as f:
            text = f.read()

        fields = text.rsplit(')', 1)[1].split()
        name = text.split('(', 1)[1].rsplit(')', 1)[0]
    except (OSError, IndexError):
        return None

    return fields[0], int(fields[1]), int(fields[2]), name


def cpu_seconds(pid):
    """The processor time that the process has used, in seconds, or None
    when there is no such process.  Linux counts it in clock ticks in the
    file stat; the BSD systems write it as M:SS.CC (H:MM:SS on a long one)
    in the column time of ps."""
    if os.path.isdir('/proc/self'):
        try:
            with open('/proc/%d/stat' % pid) as f:
                fields = f.read().rsplit(')', 1)[1].split()
        except (OSError, IndexError):
            return None

        return (int(fields[11]) + int(fields[12])) / os.sysconf('SC_CLK_TCK')

    r = subprocess.run(['/bin/ps', '-o', 'time=', '-p', str(pid)],
                       capture_output=True, text=True, timeout=60)
    text = r.stdout.strip()

    if text == '':
        return None

    seconds = 0.0

    for part in text.replace('-', ':').split(':'):
        seconds = seconds * 60 + float(part)

    return seconds


def processes():
    """Every process: its number, with what process() gives."""
    found = {}

    if os.path.isdir('/proc/self'):
        for entry in os.listdir('/proc'):
            one = process(int(entry)) if entry.isdigit() else None

            if one is not None:
                found[int(entry)] = one

        return found

    # Each column has an option of its own: with one list, FreeBSD takes what
    # follows the first equals sign as the header of that column.
    r = subprocess.run(['/bin/ps', 'axww', '-o', 'pid=', '-o', 'state=', '-o',
                        'ppid=', '-o', 'pgid=', '-o', 'ucomm='],
                       capture_output=True, text=True, timeout=60)

    for line in r.stdout.splitlines():
        pid, state, parent, group, name = line.split(None, 4)
        found[int(pid)] = (state[0].replace('I', 'S'), int(parent),
                           int(group), name.strip())

    return found


def value(variable):
    """The value of a variable of the file of the system."""
    return _ask('printf "%%s" "${%s}"' % variable)


def package(linux_name):
    """The package of the system for a program that the scripts name."""
    return _ask('platform_package "%s"' % linux_name)


NAME = value('platform_name')


def _image_id():
    """The image id of this machine (scripts/platform/image-id).  A system
    that has no install text (a Debian, for example) has none: then an id is
    made up from the platform name, and it is put into the environment as
    STRATA_TEST_IMAGE_ID, which the tools read, so that the tests that make
    a tarball can run there too."""
    r = subprocess.run(['bash', os.path.join(_platform, 'image-id')],
                       capture_output=True, text=True, timeout=30)

    if r.returncode == 0:
        return r.stdout.strip()

    machine = ''.join(c if c.isalnum() else '_'
                      for c in os.uname().machine.lower())
    made_up = '%s-0.0-%s' % ({'linux': 'ubuntu'}.get(NAME, NAME), machine)
    os.environ['STRATA_TEST_IMAGE_ID'] = made_up
    return made_up


# The id of the image that the tools make on this machine, and its OS.
IMAGE_ID = _image_id()
IMAGE_OS = IMAGE_ID.split('-')[0]
# The folder of the printer administration programs, as src/platform_*.c has.
PRINT_ADMIN_DIR = {'linux': '/usr/sbin', 'netbsd': '/usr/pkg/sbin'}.get(
    NAME, '/usr/local/sbin')
# The words of the Editor that differ, as src/platform_*.c has them.
VIEWER_DIR = {'linux': '/usr/bin', 'netbsd': '/usr/pkg/bin'}.get(
    NAME, '/usr/local/bin')
EXAMPLE_VIEWER = VIEWER_DIR + '/evince'
_LINUX_THESAURUS = ('mythes-en' if value('platform_family') == 'redhat'
                    else 'mythes-en-us')
THESAURUS_PACKAGE = {'linux': _LINUX_THESAURUS, 'netbsd': 'libreoffice',
                     'openbsd': 'libreoffice'}.get(NAME, 'en-mythes')
SPELL_PACKAGES = {
    'linux': ('packages hunspell and hunspell-en-us', 'aspell and aspell-en'),
    'netbsd': ('packages hunspell and hunspell-en_US',
               'aspell and aspell-en'),
    'openbsd': ('package hunspell', 'package hunspell'),
}.get(NAME, ('packages hunspell and en-hunspell', 'aspell and en-aspell'))

# The programs that the message about a missing checker names.
SPELL_NAMES = ('hunspell',) if NAME == 'openbsd' else ('aspell', 'hunspell')


def dictionary_package(program, linux_name, language):
    """The package of the dictionary of a language such as de_DE for
    hunspell or aspell, or None when the system has no such package;
    linux_name is the name that Debian has."""
    if NAME == 'linux':
        return linux_name

    if NAME == 'netbsd':
        short = language.split('_')[0]

        if program == 'hunspell' and short == 'pt':
            return None

        if short == 'pt' or (program == 'hunspell' and short != 'de'):
            return '%s-%s' % (program, language)

        return '%s-%s' % (program, short)

    if NAME == 'openbsd':
        # English for hunspell is part of the package hunspell.
        if program == 'hunspell' and language.startswith('en'):
            return 'hunspell'

        kind = 'aspell' if program == 'aspell' else 'mozilla-dicts'

        return '%s-%s' % (kind, language.split('_')[0])

    return '%s-%s' % (language.split('_')[0], program)


# The folders of the system programs, for a test that gives a list of its own.
SYSTEM_DIRS = {'linux': ['/usr/bin', '/bin'],
               'netbsd': ['/usr/pkg/bin', '/usr/bin', '/bin']}.get(
    NAME, ['/usr/local/bin', '/usr/bin', '/bin'])
# The options that a test needs to compile a program of its own with X11.
X_FLAGS = [] if NAME == 'linux' else [
    '-I' + value('platform_include_dirs[-1]'),
    '-L' + os.path.join(os.path.dirname(
        value('platform_include_dirs[-1]')), 'lib'),
    '-Wl,-rpath,' + os.path.join(os.path.dirname(
        value('platform_include_dirs[-1]')), 'lib')]
MAKE = value('platform_make')
PREREQS = os.path.join(_project, 'scripts', value('platform_prereqs'))
