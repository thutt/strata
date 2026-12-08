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

# The pictures of appendix C (Special Characters).  The document chars.doc
# is made by manual/mkchars.py: it holds every code of the character set in
# rows of sixteen.  The window is 800 by 950 pixels.

SCENES = [
    ("appchar-screen", "stred", ["@/chars.doc"], "wait:1", (0, 0, 800, 400)),
]
