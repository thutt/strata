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
# The picture print-headfoot-page: one page of the PDF that the Printer makes
# of the example document headfoot.doc (made by mkpicdocs.py), which has the
# running head "Harbour guide | | Tide tables" and the foot "Page N" on a
# small page.  Usage: hf-pdf.sh PRINTER DOC OUT.png
# DOC is the name headfoot.doc; the document is made here.
set -e
HERE=$(dirname "$0")
T=$(mktemp -d)
python3 -I -B "${HERE}/mkpicdocs.py" "$T"
"$1" "$T/$2" -o "$T/d.pdf" --no-banner --contents 0 >/dev/null 2>&1
pdftoppm -f 3 -l 3 -r 100 -png -singlefile "$T/d.pdf" "$T/d"
cp "$T/d.png" "$3"
rm -rf "$T"
