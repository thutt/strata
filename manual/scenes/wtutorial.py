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

# Scenes of the Writing Tools Tutorial: the sample writing.doc with the
# findings of the Writing Aids in the text.  Tools is the fifth entry of the
# bar that F12 opens (four Right keys from the first), Writing is its last
# entry (End) and Marks is the last entry of Writing (End).

SCENES = [
    ("wt-marks-menu", "stred", ["@/writing.doc"],
     "F12 Right Right Right Right Return End Return End Return wait:1",
     (0, 0, 800, 640)),
    ("wt-marked", "stred", ["@/writing.doc"],
     "F12 Right Right Right Right Return End Return End Return Return Return "
     "wait:2", (0, 0, 800, 700)),
    ("wt-finding", "stred", ["@/writing.doc"],
     "F12 Right Right Right Right Return End Return End Return Return Return "
     "wait:2 F12 Right Right Right Right Return End Return End Return Down "
     "Return wait:1 ctrl+F12 wait:2", (0, 0, 800, 950)),
]
