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

# Scenes of chapters 8 (Spell Check and Thesaurus) and 9 (Equations).

SCENES = [
    ("spell-tools-menu", "stred", ["@/memo.doc"],
     "F12 Right Right Right Right Return Right Right wait:1",
     (0, 0, 800, 100)),
    ("spell-thesaurus-menu", "stred", ["@/memo.doc"],
     "F12 Right Right Right Right Return Right Right Right wait:1",
     (0, 0, 800, 100)),
    ("spell-writing-menu", "stred", ["@/memo.doc"],
     "F12 Right Right Right Right Return End Return wait:1",
     (0, 0, 800, 100)),
    ("spell-writing-report", "stred", ["@/memo.doc"],
     "F12 Right Right Right Right Return End Return Return Return wait:2",
     (0, 0, 800, 950)),
    ("spell-ctrl-c", "stred", ["@/spelldemo.doc"], "ctrl+c wait:3"),
    ("spell-ctrl-t", "stred", ["@/spelldemo.doc"], 
     "Right Right Right Right Right Right Right ctrl+t wait:2"),
    ("spell-str-setup", HERE + "/scenes/neutral-str.sh", [],
     "End Up Return wait:1"),
    ("equations-screen", "stred", ["@/eqdemo.doc"], "wait:12",
     (0, 0, 800, 600)),
    ("equations-cursor", "stred", ["@/eqdemo.doc"], "wait:10 Down Down",
     (0, 0, 800, 600)),
    ("equations-edit", "stred", ["@/eqdemo.doc"],
     "wait:10 Down Down alt+F12 wait:1", (0, 0, 800, 130)),
    ("equations-bad", "stred", ["@/eqbad.doc"],
     "wait:3 Down Home alt+F12 ctrl+w wait:8", (0, 0, 800, 600)),
    ("equations-view", "stred", ["@/eqdemo.doc"],
     "wait:10 Down Down alt+F12 ctrl+w wait:8", (0, 0, 800, 600)),
    ("equations-grid", "stred", ["@/eqdemo.doc"],
     "alt+F12 e e e wait:1", (0, 0, 800, 780)),
    ("equations-modes", "stred", ["@/eqdemo.doc"],
     "F12 Right Return Right Right Right Return Prior wait:1"),
]
