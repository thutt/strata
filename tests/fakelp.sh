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
# A stand-in for lp, for the tests of F12, Print.  STRATA_LP names it.
#
# It appends one line to the file FAKELP_LOG: every argument in the order
# given, separated by "|".  When the last argument is a file, its size is
# recorded after "size=" and its first four bytes after "magic=".  What it
# does next depends on FAKELP_MODE: "ok" (the default) prints what the real
# lp prints, "fail" prints an error and stops with status 1, and "slow"
# waits for FAKELP_SECONDS seconds first.

log="${FAKELP_LOG:-/dev/null}"
args=""
last=""

for a in "${@}"; do
    args="${args}|${a}"
    last="${a}"
done

extra=""

if [ -f "${last}" ]; then
    extra=" size=$(($(wc -c < "${last}"))) magic=$(dd if="${last}" bs=4 count=1 2>/dev/null)"
fi

echo "lp${args}${extra}" >> "${log}"

case "${FAKELP_MODE:-ok}" in
    fail)
        echo "lp: The printer or class does not exist." >&2
        exit 1
        ;;
    slow)
        sleep "${FAKELP_SECONDS:-30}"
        ;;
    *)
        ;;
esac

echo "request id is fakeq-42 (1 file(s))"
exit 0
