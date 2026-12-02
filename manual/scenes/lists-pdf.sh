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
# The picture print-lists-page: the page of the PDF that the Printer makes
# of the example document indexlist.doc (made by mkpicdocs.py) with the
# settings List of Figures? and List of Tables?, the first page after the
# title page.  Usage: lists-pdf.sh PRINTER DOC OUT.png
# DOC is the name indexlist.doc; the document is made here.
set -e
HERE=$(dirname "$0")
T=$(mktemp -d)
python3 -I -B "${HERE}/mkpicdocs.py" "$T"
# The index is asked for too, so that the Index markers are not printed as
# text with a warning.
"$1" "$T/$2" -o "$T/d.pdf" --no-banner --contents 0 --list-figures --list-tables \
    --index >/dev/null 2>&1
pdftoppm -f 2 -l 2 -r 90 -x 60 -y 60 -W 650 -H 170 -png -singlefile \
    "$T/d.pdf" "$T/d"
cp "$T/d.png" "$3"
rm -rf "$T"
