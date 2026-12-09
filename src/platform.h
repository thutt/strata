/*
 * Copyright (c) 2026 Logic Magicians Software
 *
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
/*
 * Everything of Strata that differs from one operating system to another.
 * Each system has one source file, src/platform_NAME.c, and the Makefile
 * compiles the one of the machine (scripts/platform/name says which).  No
 * other source file tests for the system (tests/platformrules.py).
 */
#ifndef STRATA_PLATFORM_H
#define STRATA_PLATFORM_H

#include <stddef.h>

/* The folders of the system for programs, in the order of the search. */
extern const char *const platform_program_dirs[];

/* The folders in which a PDF viewer is looked for, ended by NULL. */
extern const char *const platform_viewer_dirs[];

/* The same folders as words of a sentence. */
extern const char platform_viewer_dirs_text[];

/* The folder of a TeX Live installation that was made by hand. */
extern const char platform_texlive_root[];

/* The folders added to the PATH of a child, each with a colon before it. */
extern const char platform_path_tail[];

/* The data folders of an installation of the system, ended by NULL. */
extern const char *const platform_share_dirs[];

/* A viewer named as an example, and the programs of the print system. */
extern const char platform_example_viewer[];
extern const char platform_lpadmin[];
extern const char platform_lpinfo[];

/* What to install for the spell check, as a sentence without its end. */
extern const char platform_spell_install[];

/* The package of the data of the thesaurus. */
extern const char platform_thesaurus_package[];


/*
 * Keeps what is needed to find the running program later.  Every main
 * function calls it first, with argv[0].
 */
void platform_init(const char *argv0);


/*
 * Puts the full path of the running program into out.  Returns the length,
 * or -1 when the path cannot be found or does not fit.
 */
long platform_self_path(char *out, size_t cap);


/* Closes every file descriptor from first upward. */
void platform_close_from(int first);


/* Puts the folder of the thesaurus data into out.  Returns 0, or -1. */
int platform_thesaurus_dir(char *out, size_t cap);


/* The name by which hunspell knows the dictionary of lang. */
const char *platform_dictionary(const char *lang);


/*
 * Puts into out the name of the package that holds the dictionary of a
 * language for aspell (is_aspell not 0) or hunspell.  The region may be an
 * empty text.  Returns 1, or 0 when the system has no such package.
 */
int platform_dictionary_package(int is_aspell, const char *language,
                                const char *region, char *out, size_t cap);


/* Whether a socket name that is not a file (a leading @) can be used. */
int platform_abstract_sockets(void);


/*
 * Whether the system keeps a process that has ended until its terminal has
 * taken all the output.  A terminal that has stopped reading would keep it
 * for ever, so the output that is left is discarded first (term.c).  Not 0
 * only where that is so: a pseudo terminal of Linux discards the output
 * that the other end has not read yet, which must not be done.
 */
int platform_output_holds_exit(void);


/*
 * Sends one message on a connected datagram socket without a signal; a
 * message that cannot be sent is dropped.
 */
void platform_send_datagram(int fd, const void *buf, size_t n);


/* The memory of the process now and at its peak, in KB, or -1. */
long platform_rss_kb(void);
long platform_peak_rss_kb(void);


/* The bytes of the heap that are in use, or 0 when this is not known. */
size_t platform_heap_in_use(void);


/* The size of the block that malloc gave at p, or 0 when this is not known. */
size_t platform_usable_size(void *p);

#endif
