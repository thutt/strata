/*
 * Strata is free software: you can redistribute it and/or modify it under
 * the terms of the GNU General Public License as published by the Free
 * Software Foundation, either version 3 of the License, or (at your option)
 * any later version.
 *
 * Strata is distributed in the hope that it will be useful, but WITHOUT ANY
 * WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
 * FOR A PARTICULAR PURPOSE.  See the GNU General Public License for more
 * details.
 *
 * You should have received a copy of the GNU General Public License along
 * with Strata.  If not, see <https://www.gnu.org/licenses/>.
 */
/* Copyright (c) 2026 Logic Magicians Software */

/*
 * texneed.h - what the optional TeX programs and files are for.  The one
 * list of them is the file prereqs.list (scripts/prereqs.list in the source,
 * share/strata/prereqs.list in an installation; a debug or asan build also
 * reads the file that STRATA_PREREQS names), which strata-doctor reads as
 * well; this module reads it too, so that a message of the Editor names a
 * program or a file as strata-doctor does, with its package and with what
 * is lost without it.
 */
#ifndef TEXNEED_H
#define TEXNEED_H
#include <stddef.h>

/*
 * Look up name (a program such as pdflatex or a file such as standalone.cls)
 * in the list.  Returns 1 and the Debian packages and the text of what is
 * lost, or 0 when the name is not listed or the list cannot be read.
 */
int
texneed_find(const char *name, char *packages, size_t pcap, char *lost,
             size_t lcap);


/*
 * The message for a missing program (is_file 0) or a missing TeX file
 * (is_file 1): the name, the package and what is lost, then the sentence
 * effect (what the program does instead; it may be NULL).  Returns 1 and the
 * message the first time the name is given in this run of the program, and
 * 0 (with an empty msg) for every later time, so that a message is shown
 * once for each item and not for each marker.
 */
int
texneed_notice(int is_file, const char *name, const char *effect, char *msg,
               size_t cap);


/*
 * Does a line of the log of TeX say that a file was not found ("File `x.sty'
 * not found")?  Returns 1 and the name of the file, else 0.
 */
int
texneed_missing_file(const char *text, char *name, size_t cap);


/* The message for an item, whether it was given before or not. */
void
texneed_text(int is_file, const char *name, char *msg, size_t cap);


/* Forget which items were given (for the tests). */
void
texneed_reset(void);


/* Use the list in this file instead of looking for it (for the tests). */
void
texneed_set_list(const char *path);
#endif
