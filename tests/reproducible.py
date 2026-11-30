#!/usr/bin/env python3
# Strata is free software: you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free
# Software Foundation, either version 3 of the License, or (at your option)
# any later version.
# Copyright (c) 2026 Logic Magicians Software

"""The PDF files of a release are the same bytes in every build (W117).

pdfTeX writes the time of the run into every PDF file: the creation and
modification dates and the identifier of the file.  manual/build.sh fixes
that time (SOURCE_DATE_EPOCH, else the time of the commit, with
FORCE_SOURCE_DATE=1).  The checks: the target source-date of build.sh gives
the time of the commit, or the value of SOURCE_DATE_EPOCH, or nothing outside
git; and the Printer makes one document into the same PDF file twice, in two
time zones and two languages, when the time is fixed, and into two other
files when it is not (so that the first result is not an accident).

    STRPRINT=... python3 -I -B tests/reproducible.py"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILD = os.environ.get("STRATA_BUILD_DIR", "")
STRPRINT = os.environ.get("STRPRINT", os.path.join(BUILD, "term", "strprint"))
SAMPLES = os.path.join(HERE, "samples")
LIMIT = 600
fails = 0
tmp = tempfile.mkdtemp(prefix="reprod")


def check(name, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails += 1
        if detail != "":
            print("       " + str(detail)[:300])


def source_date(script, env_extra):
    """The text that the target source-date of a build.sh prints."""
    env = {k: v for k, v in os.environ.items()
           if k not in ("SOURCE_DATE_EPOCH", "FORCE_SOURCE_DATE")}
    env.update(env_extra)
    r = subprocess.run(["bash", script, "source-date"], env=env,
                       capture_output=True, text=True, timeout=LIMIT)

    return r.stdout.strip()


def make_pdf(name, env_extra):
    """Print the sample memo to a PDF file and return its bytes (or None)."""
    env = {k: v for k, v in os.environ.items()
           if k not in ("SOURCE_DATE_EPOCH", "FORCE_SOURCE_DATE", "TZ",
                        "LANG", "LC_ALL")}
    env.update(env_extra)
    out = os.path.join(tmp, name + ".pdf")
    subprocess.run([STRPRINT, os.path.join(SAMPLES, "memo-date-table.doc"),
                    "-o", out, "--docdir", SAMPLES, "--no-error-log"],
                   cwd=tmp, env=env, capture_output=True, timeout=LIMIT)

    if not os.path.exists(out):
        return None

    return open(out, "rb").read()


# The target source-date of build.sh.
script = os.path.join(ROOT, "manual", "build.sh")
git_time = subprocess.run(
    ["git", "-C", ROOT, "log", "-1", "--format=%ct"], capture_output=True,
    text=True, timeout=LIMIT).stdout.strip()

if git_time != "":
    check("build.sh takes the time of the commit when it is not set",
          source_date(script, {}) ==
          "SOURCE_DATE_EPOCH=%s FORCE_SOURCE_DATE=1" % git_time,
          source_date(script, {}))

check("build.sh keeps a SOURCE_DATE_EPOCH that is set",
      source_date(script, {"SOURCE_DATE_EPOCH": "1700000000"}) ==
      "SOURCE_DATE_EPOCH=1700000000 FORCE_SOURCE_DATE=1",
      source_date(script, {"SOURCE_DATE_EPOCH": "1700000000"}))

outside = os.path.join(tmp, "nogit")
os.makedirs(outside)
shutil.copy(script, os.path.join(outside, "build.sh"))
check("a tree that is not in git keeps the time of the run (nothing set)",
      source_date(os.path.join(outside, "build.sh"), {}) ==
      "SOURCE_DATE_EPOCH= FORCE_SOURCE_DATE=",
      source_date(os.path.join(outside, "build.sh"), {}))

# The Printer: the same PDF file twice, in two zones and languages.
if shutil.which("pdflatex") is None or not os.path.exists(STRPRINT):
    print("SKIP: pdflatex or strprint is not there (STRPRINT=%s)" % STRPRINT)
else:
    fixed = {"SOURCE_DATE_EPOCH": "1700000000", "FORCE_SOURCE_DATE": "1"}
    a = make_pdf("a", dict(fixed, TZ="America/Los_Angeles", LANG="C.UTF-8"))
    b = make_pdf("b", dict(fixed, TZ="Asia/Tokyo", LANG="C"))
    check("the PDF file is made", a is not None and b is not None)
    check("with the time fixed, two zones and two languages give the same "
          "PDF file", a is not None and a == b)
    check("the creation date of the PDF file is the fixed time (UTC)",
          a is not None and b"D:20231114221320Z" in a,
          "" if a is None else a[a.find(b"CreationDate"):][:60])
    c = make_pdf("c", {})
    time.sleep(2)
    d = make_pdf("d", {})
    check("without the time fixed, two runs give two PDF files (the check "
          "above can tell)", c is not None and d is not None and c != d)

shutil.rmtree(tmp, ignore_errors=True)
print("reproducible: %d failures" % fails)
sys.exit(1 if fails else 0)
