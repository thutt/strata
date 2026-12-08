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

import sys
sys.path.insert(0, "..")
out = [".doc Equation probe", ".h1 Probe"]
n = 0
for ln in open(sys.argv[1]):
    ln = ln.rstrip("\n")
    if ln.startswith("#") or not ln.strip():
        continue
    tex = ln.partition(" ;; ")[0]
    n += 1
    out.append("")
    out.append("N%d {eq:%s}" % (n, tex.replace("{", "{{").replace("}", "}}")))
open(sys.argv[2], "w").write("\n".join(out) + "\n")
