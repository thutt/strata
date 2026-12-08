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
        r = subprocess.run(['ps', '-o', 'rss=', '-p', str(pid)],
                           capture_output=True, text=True, check=True,
                           timeout=30)
        out['VmRSS'] = int(r.stdout)

    return out


def value(variable):
    """The value of a variable of the file of the system."""
    return _ask('printf "%%s" "${%s}"' % variable)


def package(linux_name):
    """The package of the system for a program that the scripts name."""
    return _ask('platform_package "%s"' % linux_name)


NAME = value('platform_name')
MAKE = value('platform_make')
PREREQS = os.path.join(_project, 'scripts', value('platform_prereqs'))
