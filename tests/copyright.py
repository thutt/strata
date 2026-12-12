#!/usr/bin/env python3
# Strata is free software: you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free
# Software Foundation, either version 3 of the License, or (at your option)
# any later version.
# Copyright (c) 2026 Logic Magicians Software

"""Every text file of the repository carries the notice of the copyright:
the words "Copyright (c)" and "Logic Magicians Software" in the first 40
lines or in the last 40 lines (a text for readers, such as the install text,
has it at the end).  A release is not made while a file lacks it (scripts/strata-release
runs this test first).  The files that cannot carry a notice are listed in
EXEMPT below with the reason: binary files (pictures, documents, PDF files),
data that a program or a test reads as it is, files that a program writes
again, and text of other people.

    python3 -I -B tests/copyright.py [ROOT]

ROOT is the root of the repository (default: the parent of this directory).
The files are those that git lists (git ls-files).  The exit status is 1 when
a file lacks the notice."""
import sys as _s; _s.dont_write_bytecode = True
import os, subprocess, sys

# A path prefix or a path with the reason.  Files below a prefix that ends in
# a slash are exempt.
EXEMPT = (
    ('tests/data/', 'data that tests read as it is'),
    ('tools/dviview/tests/data/', 'data that tests of the Viewer read'),
    ('tests/memtest.expect', 'the expected output of a test'),
    ('manual/mathsyms.sizes', 'a file that mkmathcheat.py writes again'),
    ('manual/challenge/pictures/pages.txt', 'data of a picture'),
    ('samples/fonts/specimen.txt', 'the text of a sample of fonts'),
    ('COPYING', 'the text of the license, of other people'),
    ('tex/', 'the LaTeX files of the Printer, with their own license'),
    ('docs/probe/out-deep.txt', 'a print of the earlier product, of other '
     'people'),
    ('docs/probe/out-deep2.txt', 'a print of the earlier product, of other '
     'people'),
    ('docs/probe/out-pl0.txt', 'a print of the earlier product, of other '
     'people'),
    ('docs/probe/out-pl1.txt', 'a print of the earlier product, of other '
     'people'),
    ('docs/probe/out-pl2.txt', 'a print of the earlier product, of other '
     'people'),
    ('docs/probe/out-pl5.txt', 'a print of the earlier product, of other '
     'people'),
    ('docs/probe/print-probe1-all.txt', 'a print of the earlier product, of other '
     'people'),
    ('docs/probe/tables-orig-tabprobe-generic.txt', 'a print of the earlier product, of other '
     'people'),
    ('tests/storydays.txt', 'a file that scripts/story-days writes again'),
    ('manual/pictures.txt', 'a file that checkpictable.py writes again'),
    ('manual/mathsyms.txt', 'the list of symbols that a program reads'),
    ('manual/mathsyms-left-out.txt', 'the list of symbols that a program '
                                     'reads'),
)
NOTICE = (b'Copyright (c)', b'Logic Magicians Software')

# Files of the earlier product (the help texts and the like) are of other
# people.  They must never be committed or published: a tracked file below one
# of these paths fails the test, and a release is not made.
FORBIDDEN = (
    'notes/help/',
    'modernization/',
)


def exempt(path):
    """The reason when the file needs no notice, else None."""
    for prefix, why in EXEMPT:
        if path == prefix or (prefix.endswith('/') and
                              path.startswith(prefix)):
            return why
    return None


def main(argv):
    """Check the files; return the exit status."""
    root = argv[1] if len(argv) > 1 else os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))
    out = subprocess.run(['git', '-C', root, 'ls-files', '-z'],
                         capture_output=True, check=True, timeout=120).stdout
    missing = []
    checked = 0
    forbidden = []
    for name in out.decode('utf-8', 'replace').split('\0'):
        path = os.path.join(root, name)
        if any(name.startswith(prefix) for prefix in FORBIDDEN):
            forbidden.append(name)

            continue

        if name == '' or not os.path.isfile(path) or os.path.islink(path):
            continue
        with open(path, 'rb') as f:
            data = f.read(8000)
        if b'\0' in data[:2000] or exempt(name) is not None:
            continue
        checked += 1
        with open(path, 'rb') as f:
            lines = f.read().split(b'\n')
        head = b'\n'.join(lines[:40])
        tail = b'\n'.join(lines[-40:])
        if not (all(word in head for word in NOTICE) or
                all(word in tail for word in NOTICE)):
            missing.append(name)
    for name in missing:
        print('FAIL no notice of the copyright: %s' % name)
    for name in forbidden:
        print('FAIL a file of the earlier product is tracked: %s' % name)
    print('copyright: %d files checked, %d without the notice, %d files of '
          'the earlier product' % (checked, len(missing), len(forbidden)))

    return 1 if missing or forbidden else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
