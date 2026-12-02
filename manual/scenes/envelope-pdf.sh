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
# The picture print-envelope-sample: the page of the PDF that the Printer
# makes of a sample envelope, the number 10 envelope of samples/envelopes.
# The page is the envelope: wide, with the sender at the top left and the
# recipient below the middle.  Usage: envelope-pdf.sh PRINTER DOC OUT.png
# DOC is the path of the sample, relative to the root of the source tree.
set -e
T=$(mktemp -d)
"$1" "$2" -o "$T/e.pdf" --no-banner >/dev/null 2>&1
pdftoppm -f 1 -l 1 -r 72 -png -singlefile "$T/e.pdf" "$T/e"
cp "$T/e.png" "$3"
rm -rf "$T"
