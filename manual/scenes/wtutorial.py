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
