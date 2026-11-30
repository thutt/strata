LaTeX files that Strata brings with it
======================================

This folder holds the LaTeX package pmboxdraw, which the Printer of Strata
needs for the box drawing and block characters (U+2500 to U+259F).  Several
systems have no package of it (Rocky Linux and the systems like it have
none), and the same copy is used on every system, so that a print looks the
same everywhere.

The files:

  pmboxdraw.sty         The package, version 2019/12/05 v1.4.
  pmboxdrawenc.dfu      The encoding definitions that the package reads.
  lppl-1-3c.txt         The text of the license, version 1.3c.

Source: the package pmboxdraw of CTAN (the directory macros/latex/contrib/
pmboxdraw), by Heiko Oberdiek and the Oberdiek Package Support Group
(https://github.com/ho-tex/pmboxdraw).  The two files are copies of the
files of the distribution of TeX Live 2024, which are the generated files
of pmboxdraw.dtx, and they are not changed.

License: the LaTeX Project Public License, version 1.3c or later (see
lppl-1-3c.txt).  The package may be distributed with Strata; the files
must not be changed under the same name, and a changed file has to be
renamed.

The Printer (strprint) puts this folder first in the search path of
pdflatex and latex (the variable TEXINPUTS), so that its copy is found
before a copy of the system.  The folder is installed as
share/strata/tex next to the programs, and the build directory has a link
of that name to this folder.
