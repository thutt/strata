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
# A fake shell for the test that the F12 menu starts no shell: it appends
# a line to the file named by ${FAKESHELL_LOG} and ends at once, so that the
# Editor comes back.  The tests set ${SHELL} to it, so that any call that the
# Editor still made to a shell would be recorded.
#
set -o pipefail;
set -o nounset;
set -o errexit;

echo "fake shell ran" >> "${FAKESHELL_LOG}"
