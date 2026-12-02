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
# A stand-in for lpstat, for the tests of F12, Print and of Setup.
# STRATA_LPSTAT names it.  "lpstat -a" lists the queues in FAKELPSTAT_QUEUES
# (names separated by spaces; "laser" and "office" when the variable is not
# set, none when it is set and empty); the queues named in FAKELPSTAT_OFF do
# not accept jobs.  "lpstat -d" tells the default queue, FAKELPSTAT_DEFAULT
# ("laser" when the variable is not set, none when it is set and empty).

case "${1}" in
-a)
    for q in ${FAKELPSTAT_QUEUES-laser office}; do
        state="accepting"

        for off in ${FAKELPSTAT_OFF-}; do
            if [ "${off}" = "${q}" ]; then
                state="not accepting"
            fi
        done

        echo "${q} ${state} requests since Mon 01 Jan 2026 10:00:00 AM UTC"
    done
    ;;
-d)
    if [ -n "${FAKELPSTAT_DEFAULT-laser}" ]; then
        echo "system default destination: ${FAKELPSTAT_DEFAULT-laser}"
    else
        echo "no system default destination"
    fi
    ;;
*)
    echo "fakelpstat: only -a and -d are known" >&2
    exit 1
    ;;
esac
