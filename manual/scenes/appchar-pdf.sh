#!/bin/sh
# Copyright (c) 2026 Logic Magicians Software
#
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
#
# The picture appchar-print: the first page of the PDF that the Printer makes
# of the character table chars.doc (made by manual/mkchars.py), cut to the
# table.  Usage: appchar-pdf.sh PRINTER DOC OUT.png
# The page is taken at 90 dots to the inch, as the first picture was.  The
# Printer warns of the characters that no font has: the warnings are the
# subject of the picture, so the exit status of the warnings is accepted.
set -e
T=$(mktemp -d)
"$1" "$2" -o "$T/c.pdf" --contents 0 --docdir "$(dirname "$2")" 2>/dev/null || [ $? -eq 4 ]
pdftoppm -f 1 -l 1 -r 90 -x 0 -y 60 -W 760 -H 360 -png -singlefile \
    "$T/c.pdf" "$T/c"
cp "$T/c.png" "$3"
rm -rf "$T"
