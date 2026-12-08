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

# The picture of the sample letters (chapter 2, New): the letter to the
# utility on the screen.  The document sample-letter.doc is a copy of the
# letter samples/letters/complaint-to-utility-us.doc, which shots.py puts into
# the folder of the scene.  The window is 800 by 950 pixels.

SCENES = [
    ("file-letter-screen", "stred", ["@/sample-letter.doc"], "wait",
     (0, 0, 800, 600)),
]
