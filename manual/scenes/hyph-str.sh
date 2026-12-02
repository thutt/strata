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
# Starts the Document Manager for the pictures of Maintain Dictionaries: the
# settings folder holds a personal word list and a personal hyphenation list
# that the picture shows (the panel shows no folder of the machine).
# Usage: hyph-str.sh [ARGUMENTS OF str]
# The variables XBIN and STRATA_HOME are those of shots.py.
set -e
mkdir -p "${STRATA_HOME}"
chmod 700 "${STRATA_HOME}"
printf 'apple\nharbor\nMacPherson\nquorum\nZimmerman\n' \
    > "${STRATA_HOME}/dictionary"
printf 'al-go-rithm\nArm-strong\n=Jacksonville\nMac-Pher-son\nref-er-ence\nZim-mer-man\n' \
    > "${STRATA_HOME}/hyphenation"
chmod 600 "${STRATA_HOME}/dictionary" "${STRATA_HOME}/hyphenation"
exec "${XBIN}/str" "$@"
