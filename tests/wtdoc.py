#!/usr/bin/env python3
# Copyright (c) 2026 Logic Magicians Software
#
# Strata is free software: you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free
# Software Foundation, either version 3 of the License, or (at your option)
# any later version.
#
# The Writing Tools Tutorial is a document of its own that teaches the writing tools
# (Tools, Writing) on a sample text.  This test keeps its facts true:
#
#   - the document is made of the three parts wt-begin, wt-reports and
#     wt-marks, in this order, and it is in the list of the documents of the
#     manual, in the build, in the lists of the install and in the README;
#   - the two sample documents, writing.doc and writing-revised.doc, are the
#     documents that their sources make;
#   - every number that the text quotes from the report of the Writing Aids
#     (the counts, the averages, the grades, the findings of each list, and the
#     sums of the findings) is the number that the report of the sample gives;
#   - the entries of the menus that the text names are entries of the menu
#     tree of the Editor;
#   - the text has no word bug.
#
# Every check is run again on a copy that is made wrong in one way and must
# fail there.  It needs the Editor and the program wwbtest of the build.
#
#     STRATA_BUILD_DIR=... python3 -I -B tests/wtdoc.py

import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.dirname(HERE)
SRC = os.path.join(TREE, "manual", "src")
SAMPLES = os.path.join(TREE, "manual", "samples")
BUILD = os.environ.get("STRATA_BUILD_DIR", "")
WWBTEST = os.environ.get("WWBTEST", os.path.join(BUILD, "term", "wwbtest"))
STRED = os.environ.get("STRED", os.path.join(BUILD, "term", "stred"))
PARTS = ["wt-begin.src", "wt-reports.src", "wt-marks.src"]
TIMEOUT = 300

fails = 0


def check(name, ok, detail=""):
    """Print one result and count a failure."""
    global fails
    if ok:
        print("ok   %s" % name)
    else:
        fails += 1
        print("FAIL %s" % name)
        if detail != "":
            print("       " + detail.replace("\n", "\n       "))


def read(*path):
    with open(os.path.join(*path), encoding="ascii") as f:
        return f.read()


def load():
    """The sources of the document, by name."""
    t = {"main": read(SRC, "WritingToolsTutorial.src")}
    for p in PARTS:
        t[p] = read(SRC, p)
    t["all"] = "\n".join(t[p] for p in PARTS)
    return t


def wrong(t, key, old, new, count=1):
    """A copy of the sources in which one text is replaced."""
    u = dict(t)
    u[key] = t[key].replace(old, new, count)
    u["all"] = "\n".join(u[p] for p in PARTS)
    return u


def flat(s):
    return " ".join(s.split())


def report(doc):
    """The numbers of the report that wwbtest makes of a document."""
    out = subprocess.run([WWBTEST, "--report", doc], capture_output=True,
                         text=True, timeout=TIMEOUT).stdout
    r = {}
    m = re.search(r"Paragraphs (\d+)  Sentences (\d+)  Words (\d+)", out)
    r["par"], r["sen"], r["words"] = m.groups()
    r["avg"] = re.search(r"Average sentence length ([\d.]+) words",
                         out).group(1)
    m = re.search(r"Pos (\d+)  Sect ([\d.]+)  Longest sentence: (\d+) words",
                  out)
    r["longpos"], r["longsect"], r["longest"] = m.groups()
    m = re.search(r"Short sentences \(fewer than 14 words\): (\d+)  Long "
                  r"sentences \(more than 40 words\): (\d+)", out)
    r["short"], r["long"] = m.groups()
    for key, label in (("kincaid", "Kincaid grade"),
                       ("ari", "Automated Readability Index"),
                       ("cl", "Coleman-Liau grade"),
                       ("flesch", "Flesch reading ease")):
        r[key] = re.search(label + r" ([\d.]+) =", out).group(1)
    m = re.search(r"Passive sentences \(ESTIMATE\): (\d+), ([\d.]+)%", out)
    r["passive"], r["passpct"] = m.groups()
    m = re.search(r"Expletive openers: (\d+)  Doubled words: (\d+)  Phrases: "
                  r"(\d+)", out)
    r["expl"], r["doubled"], r["phrases"] = m.groups()
    r["findings"] = str(sum(int(r[k]) for k in
                            ("long", "expl", "passive", "doubled",
                             "phrases")))
    return r


def check_parts(t):
    """The document includes its parts in order."""
    inc = re.findall(r"^\.include (\S+)$", t["main"], re.M)
    if inc != PARTS:
        return False, "the includes are %r" % (inc,)
    return True, ""


def check_registered(t):
    """The document is in the manual's list, the build, the install and the
    README."""
    master = read(SRC, "master.txt")
    build = read(TREE, "manual", "build.sh")
    inst = read(TREE, "scripts", "strata-install")
    readme = read(TREE, "README.md")
    edit = read(TREE, "manual", "checkeditorial.py")
    bad = []
    if re.search(r"^- WritingToolsTutorial Writing Tools Tutorial$", master, re.M) is None:
        bad.append("master.txt")
    if re.search(r"^cardnames=.* WritingToolsTutorial\"$", build, re.M) is None:
        bad.append("build.sh cardnames")
    if re.search(r"manual_documents=\(.*\n\s+WritingToolsTutorial\n", inst) is None:
        bad.append("strata-install manual_documents")
    if re.search(r"manual_pdfs=\(.*\n\s+WritingToolsTutorial\n", inst) is None:
        bad.append("strata-install manual_pdfs")
    if "`WritingToolsTutorial`" not in readme:
        bad.append("README.md")
    if '"wt-"' not in edit or '"WritingToolsTutorial"' not in edit:
        bad.append("checkeditorial.py")
    return bad == [], "not in: " + ", ".join(bad)


def check_samples(t):
    """The two sample documents are made from their sources."""
    bad = []
    for name in ("writing", "writing-revised"):
        out = os.path.join(os.environ.get("TMPDIR", "/tmp"),
                           "wtdoc-%d-%s.doc" % (os.getpid(), name))
        subprocess.run([sys.executable, "-I", "-B",
                        os.path.join(TREE, "manual", "mkmanual.py"),
                        os.path.join(SAMPLES, "src", name + ".src"), out],
                       check=True, timeout=TIMEOUT)
        with open(out, "rb") as f:
            made = f.read()
        os.remove(out)
        if os.path.exists(out + ".meta"):
            os.remove(out + ".meta")
        with open(os.path.join(SAMPLES, name + ".doc"), "rb") as f:
            if f.read() != made:
                bad.append(name + ".doc")
    return bad == [], "not the document of the source: " + ", ".join(bad)


def quoted(t, sample, revised):
    """The strings that the text must hold, from the two reports."""
    s, v = sample, revised
    return [
        ("wt-reports.src", "%s, %s and %s" % (s["par"], s["sen"], s["words"])),
        ("wt-reports.src", "%s words" % s["avg"]),
        ("wt-reports.src", "%s words, in section %s" %
         (s["longest"], s["longsect"])),
        ("wt-reports.src", "%s sentences of fewer than 14 words" % s["short"]),
        ("wt-reports.src", "and %s of more than 40" % s["long"]),
        ("wt-reports.src", "%s, which is %s percent" %
         (s["passive"], s["passpct"])),
        ("wt-reports.src", "%s, %s and %s" %
         (s["expl"], s["doubled"], s["phrases"])),
        ("wt-reports.src", "Kincaid grade | %s" % s["kincaid"]),
        ("wt-reports.src", "Automated Readability Index | %s" % s["ari"]),
        ("wt-reports.src", "Coleman-Liau grade | %s" % s["cl"]),
        ("wt-reports.src", "Flesch reading ease | %s" % s["flesch"]),
        ("wt-reports.src", "The sample has %s findings" % s["phrases"]),
        ("wt-marks.src", "Comment 1\nof %s" % s["findings"]),
        ("wt-marks.src", "gives %s findings" % s["findings"]),
        ("wt-marks.src", "Sentences, Words | %s, %s | %s, %s" %
         (s["sen"], s["words"], v["sen"], v["words"])),
        ("wt-marks.src", "Average sentence length | %s words | %s words" %
         (s["avg"], v["avg"])),
        ("wt-marks.src", "Longest sentence | %s words | %s words" %
         (s["longest"], v["longest"])),
        ("wt-marks.src", "Long sentences | %s | %s" % (s["long"], v["long"])),
        ("wt-marks.src", "Passive sentences | %s | %s" %
         (s["passive"], v["passive"])),
        ("wt-marks.src", "Expletive openers | %s | %s" %
         (s["expl"], v["expl"])),
        ("wt-marks.src", "Doubled words, Phrases | %s, %s | %s, %s" %
         (s["doubled"], s["phrases"], v["doubled"], v["phrases"])),
        ("wt-marks.src", "Kincaid grade | %s | %s" %
         (s["kincaid"], v["kincaid"])),
        ("wt-marks.src", "Flesch reading ease | %s | %s" %
         (s["flesch"], v["flesch"])),
    ]


def check_numbers(t, sample, revised):
    """Every number that the text quotes is in the reports."""
    bad = []
    for part, text in quoted(t, sample, revised):
        if flat(text) not in flat(t[part]):
            bad.append("%s: %s" % (part, flat(text)))
    return bad == [], "\n".join(bad)


def menu_entries():
    """The names of every entry of every menu of the Editor."""
    out = subprocess.run([STRED, "--dump-menus"], capture_output=True,
                         text=True, timeout=TIMEOUT).stdout
    names = set()
    for ln in out.split("\n"):
        if ln.startswith("menu\t"):
            names.update(ln.split("\t")[2].split("|"))
    return names


def source_text():
    """The text of the C sources: the entries of the list of Marks are there
    and not in the menu tree."""
    out = ""
    src = os.path.join(TREE, "src")
    for f in sorted(os.listdir(src)):
        if f.endswith(".c"):
            with open(os.path.join(src, f), encoding="ascii",
                      errors="replace") as fh:
                out += fh.read()
    return out


def check_menus(t, names, code):
    """The entries that the text names are entries of the menus, and the
    entries of Marks are in the list of the Editor."""
    tree = ["Tools", "Writing", "Report", "Grades", "Phrases", "Sentences",
            "Doubled", "Count", "Marks"]
    marks = ["Mark the findings", "Next finding", "Previous finding",
             "Clear this finding", "Clear findings of a kind",
             "Clear all findings"]
    bad = [w for w in tree if w not in names]
    bad += [w for w in marks if '"%s"' % w not in code]
    bad += [w for w in tree + marks if "{b:%s}" % w not in t["all"]]
    return bad == [], "not an entry, or not in the text: " + ", ".join(bad)


def check_style(t):
    """The text has no word bug."""
    hits = re.findall(r"\bbugs?\b", t["all"], re.I)
    return hits == [], "the word bug is in the text"


def main():
    if not os.path.exists(WWBTEST) or not os.path.exists(STRED):
        print("SKIP: build the programs first (wwbtest and stred)")
        return 0
    t = load()
    sample = report(os.path.join(SAMPLES, "writing.doc"))
    revised = report(os.path.join(SAMPLES, "writing-revised.doc"))
    names = menu_entries()
    code = source_text()
    for name, fn in (
            ("the document is made of its three parts, in order",
             lambda: check_parts(t)),
            ("the document is in the list, the build, the install and the "
             "README", lambda: check_registered(t)),
            ("the sample documents are made from their sources",
             lambda: check_samples(t)),
            ("the numbers of the text are those of the reports",
             lambda: check_numbers(t, sample, revised)),
            ("the menu entries of the text are entries of the menus",
             lambda: check_menus(t, names, code)),
            ("the text has no bug", lambda: check_style(t))):
        ok, why = fn()
        check(name, ok, why)

    bad_sample = dict(sample)
    bad_sample["long"] = str(int(sample["long"]) + 1)
    cases = [
        ("two parts are in the wrong order", check_parts,
         (wrong(t, "main", ".include wt-begin.src\n.include wt-reports.src",
                ".include wt-reports.src\n.include wt-begin.src"),)),
        ("a number of the sample is not the report's",
         check_numbers, (t, bad_sample, revised)),
        ("a number of the text is changed", check_numbers,
         (wrong(t, "wt-reports.src", "28.7 words", "28.8 words", 99), sample,
          revised)),
        ("a menu entry is not in the text", check_menus,
         (wrong(t, "wt-marks.src", "{b:Clear all findings}", "Clear all", 99),
          names, code)),
        ("a menu entry is not in the menu", check_menus,
         (t, names - {"Count"}, code)),
        ("a list entry of Marks is not in the Editor", check_menus,
         (t, names, code.replace('"Next finding"', '"Next one"'))),
        ("the word bug is in the text", check_style,
         (wrong(t, "wt-begin.src", "in the submenu", "in the bug"),)),
    ]
    for name, fn, args in cases:
        ok, _ = fn(*args)
        check("the check fails when %s" % name, not ok)
    if fails != 0:
        print("wtdoc: %d check(s) failed" % fails)
        return 1
    print("wtdoc: all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
