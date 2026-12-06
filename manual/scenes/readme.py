# Strata is free software: you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free
# Software Foundation, either version 3 of the License, or (at your option)
# any later version.
# Copyright (c) 2026 Logic Magicians Software

# The screenshots of the file README.md.  The Editor is the X11 version.  The
# last scenes open the Reference Manual in the outline view.

# The window is 50 rows high (19 pixels for each row).
H = "height:950 "
PREVIEW = ("F12 Right Right Right Return Right Right Return Return Insert "
           "wait:30 win:preview.dvi wait:3")

SCENES = [
    ("readme-unstructured", "stred", ["%S/readme-letter.doc"],
     H + "wait:3", (0, 0, 800, 950)),
    ("readme-structured", "stred", ["%S/readme-paper.doc"],
     H + "Down Down Down wait:40", (0, 0, 800, 950)),
    ("readme-preview", "stred", ["%S/readme-paper.doc"],
     H + "Down Down Down wait:40 " + PREVIEW +
     " wm size:preview.dvi:900:880 move:stred:0:30 move:preview.dvi:700:90 "
     "wait:2 root wait:2",
     (0, 0, 1650, 1060)),
    ("readme-outline-2", "stred", ["%S/readme-handbook.doc"],
     H + "wait:6 alt+2 wait:3", (0, 0, 800, 950)),
    ("readme-outline-3", "stred", ["%S/readme-handbook.doc"],
     H + "wait:6 alt+3 Down Down Down Down Down Down Down KP_Add wait:3",
     (0, 0, 800, 950)),
]
