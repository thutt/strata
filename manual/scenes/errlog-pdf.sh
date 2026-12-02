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
# The picture print-errlog: the Error Log, the last page of the PDF that the
# Printer makes of the test document.  Usage: errlog-pdf.sh PRINTER DOC OUT.png
set -e
# The scratch folder is made under the directory for temporary files of the
# run and is removed when the script ends, however it ends.
T=$(mktemp -d)
trap 'rm -rf "${T}"' EXIT
# The document is copied to the scratch folder, and the Printer runs in it
# through a private view of the file system (made by bwrap: nothing is
# changed on the machine) that shows the folder as /home/writer/documents, so
# that the folders named in the Error Log do not depend on where the tree is.
mkdir "${T}/tmp"
cp "${2}" "${T}/d.doc"
(bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /home \
    --bind "${T}" /home/writer/documents --chdir /home/writer/documents \
    --bind "${T}/tmp" /home/writer/tmp --setenv TMPDIR /home/writer/tmp \
    "${1}" d.doc -o e.pdf --docdir /home/writer/documents \
    --workingdir /home/writer/documents 2>/dev/null) || [ $? -eq 4 ]
N=$(pdfinfo "${T}/e.pdf" | awk '/^Pages:/ {print $2}')
pdftoppm -f "${N}" -l "${N}" -r 100 -x 50 -y 0 -W 750 -H 480 -png \
    -singlefile "${T}/e.pdf" "${T}/e"
cp "${T}/e.png" "${3}"
