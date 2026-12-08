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
# Copyright (c) 2026 Logic Magicians Software

# A picture of chapter 3 that needs a document from the root of the sample
# directory: the title of a document as the Editor shows it.  The Document
# Manager has no pictures here any more; its panels are in scenes/str.py.

SCENES = [
    ("edit-a-title", "stred", ["@/report.doc"],
     "F12 Right Right Return Return text:Quarterly_report Return "
     "text:Third_quarter wait:1", (0, 0, 800, 160)),
]
