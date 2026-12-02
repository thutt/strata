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
# A stand-in for a terminal program, for the test of scripts/str-dev: it
# records its arguments and its process number in the directory named by
# FAKETERM_REC and then waits until it is killed.
#
set -o pipefail;
set -o nounset;
set -o errexit;

printf '%s\n' "${@}" > "${FAKETERM_REC}/args"
echo "${$}" > "${FAKETERM_REC}/pid"
exec sleep 300
