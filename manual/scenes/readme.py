# Strata is free software: you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free
# Software Foundation, either version 3 of the License, or (at your option)
# any later version.
# Copyright (c) 2026 Logic Magicians Software

# The screenshots of the file README.md.  The Editor is the X11 version.  The
# last scenes open the Reference Manual in the outline view.

# The window is 50 rows high (19 pixels for each row).  Every picture is a
# desktop: a window manager gives the windows their frames and title bars.
H = "height:950 "
DESK = (" wm move:stred:100:40 desk:560:640:1000:30 move:stred:100:40 "
        "wait:2 root wait:2")
ONE = (0, 0, 1240, 1100)
PREVIEW = ("F12 Right Right Right Return Right Right Return Return Insert "
           "wait:30 win:preview.dvi wait:3")

SCENES = [
    ("readme-unstructured", "stred", ["%S/readme-letter.doc"],
     H + "wait:3" + DESK, ONE),
    ("readme-structured", "stred", ["%S/readme-paper.doc"],
     H + "Down Down Down wait:40" + DESK, ONE),
    ("readme-preview", "stred", ["%S/readme-paper.doc"],
     H + "Down Down Down wait:40 " + PREVIEW +
     " wm size:preview.dvi:900:850 move:stred:100:40 "
     "desk:300:700:1580:990 move:stred:100:40 move:preview.dvi:800:100 "
     "wait:2 root wait:2", (0, 0, 1700, 1100)),
    ("readme-outline-2", "stred", ["%S/readme-handbook.doc"],
     H + "wait:6 alt+2 wait:3" + DESK, ONE),
    ("readme-outline-3", "stred", ["%S/readme-handbook.doc"],
     H + "wait:6 alt+3 Down Down Down Down Down Down Down KP_Add wait:3" +
     DESK, ONE),
]
