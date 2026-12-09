#!/bin/bash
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
# A stand-in for the Printer (strprint), for tests/pvcache.py.  It records
# each run in the file named by PVLOG ("run" and the SHA-256 of the part
# document it was given), writes a DVI file of PVDVI_BYTES bytes (default
# 200) to the file after -o, and writes an error file that says no errors,
# with the status PVPR_STATUS (default 0), which is also its exit status.
#
set -o pipefail;
set -o nounset;

doc="${1}"
out=""
errs=""

while [ "${#}" -gt 0 ]; do
    case "${1}" in
        -o)
            out="${2}"
            shift
            ;;
        --errors)
            errs="${2}"
            shift
            ;;
    esac

    shift
done

sum="$(cksum < "${doc}" | tr ' ' '-')"
echo "run ${sum}" >> "${PVLOG}"
printf '\367\002' > "${out}"
dd if=/dev/zero bs="${PVDVI_BYTES:-200}" count=1 2>/dev/null >> "${out}"
status="${PVPR_STATUS:-0}"

if [ -n "${errs}" ]; then
    {
        echo "STRATA-ERRORS 1"
        echo "end errors=0 warnings=0 dropped=0 status=${status}"
    } > "${errs}"
fi

exit "${status}"
