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

/* texneed.c - the facts about the optional TeX items; see texneed.h. */
#include "platform.h"
#include "util.h"
#include "texneed.h"
#include "build_type.h"
#include <limits.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#define TN_SEEN_MAX 32
#define TN_NAME_MAX 96

static char list_path[PATH_MAX];
static char seen[TN_SEEN_MAX][TN_NAME_MAX];
static int nseen;


void
texneed_set_list(const char *path)
{
    str_copy(list_path, sizeof list_path, path != NULL ? path : "");
}


void
texneed_reset(void)
{
    nseen = 0;
}


/*
 * Open the list: the file that texneed_set_list gave, else
 * share/strata/prereqs.list above the folder of the program (an
 * installation under any prefix and a build folder), else the install
 * folders.
 */
static FILE *
open_list(void)
{
    char self[PATH_MAX];
    char path[PATH_MAX + 32];
    ssize_t k;
    FILE *fp;

    if (list_path[0] != '\0') {
        return fopen(list_path, "r");
    }

    /* A debug or asan build reads the file that the variable names, as it
       reads STRATA_PROGRAM_DIRS: the tests that run a copy of a program
       (with nothing beside it) name the list of the source tree. */
    if (strata_release == 0 && getenv("STRATA_PREREQS") != NULL &&
        getenv("STRATA_PREREQS")[0] == '/') {
        return fopen(getenv("STRATA_PREREQS"), "r");
    }

    k = platform_self_path(self, sizeof self);

    if (k > 0) {
        char *sl;

        sl = strrchr(self, '/');

        if (sl != NULL) {
            *sl = '\0';
            snprintf(path, sizeof path, "%s/../share/strata/prereqs.list",
                     self);
            fp = fopen(path, "r");

            if (fp != NULL) {
                return fp;
            }
        }
    }

    fp = NULL;

    for (int i = 0; fp == NULL && platform_share_dirs[i] != NULL; i++) {
        snprintf(path, sizeof path, "%s/prereqs.list",
                 platform_share_dirs[i]);
        fp = fopen(path, "r");
    }

    return fp;
}


/* Split a line of the list at its vertical bars; returns the field count. */
static int
split_fields(char *line, char *field[], int max)
{
    int n = 0;

    while (n < max) {
        field[n++] = line;
        line = strchr(line, '|');

        if (line == NULL) {
            break;
        }

        *line++ = '\0';
    }

    return n;
}


int
texneed_find(const char *name, char *packages, size_t pcap, char *lost,
             size_t lcap)
{
    FILE *fp = open_list();
    char line[512];
    int found = 0;

    if (pcap > 0) {
        packages[0] = '\0';
    }

    if (lcap > 0) {
        lost[0] = '\0';
    }

    if (fp == NULL) {
        return 0;
    }

    while (found == 0 && fgets(line, sizeof line, fp) != NULL) {
        char *field[4];
        size_t n = strlen(line);

        while (n > 0 && (line[n - 1] == '\n' || line[n - 1] == '\r')) {
            line[--n] = '\0';
        }

        if (line[0] == '#' || split_fields(line, field, 4) != 4) {
            continue;
        }

        if (strcmp(field[1], name) == 0) {
            str_copy(packages, pcap, field[2]);
            str_copy(lost, lcap, field[3]);
            found = 1;
        }
    }

    fclose(fp);

    return found;
}


int
texneed_missing_file(const char *text, char *name, size_t cap)
{
    const char *a = strstr(text, "File `");
    size_t len = a != NULL ? strcspn(a + 6, "'") : 0;

    if (len == 0 || len >= cap ||
        strncmp(a + 6 + len, "' not found", 11) != 0) {
        if (cap > 0) {
            name[0] = '\0';
        }

        return 0;
    }

    memcpy(name, a + 6, len);
    name[len] = '\0';

    return 1;
}


void
texneed_text(int is_file, const char *name, char *msg, size_t cap)
{
    char packages[160];
    char lost[240];

    if (texneed_find(name, packages, sizeof packages, lost,
                     sizeof lost) != 0) {
        snprintf(msg, cap, "The %s %s is missing (package %s); lost: %s",
                 is_file != 0 ? "TeX file" : "program", name, packages,
                 lost);
    } else {
        snprintf(msg, cap, "The %s %s is missing",
                 is_file != 0 ? "TeX file" : "program", name);
    }
}


int
texneed_notice(int is_file, const char *name, const char *effect, char *msg,
               size_t cap)
{
    if (cap > 0) {
        msg[0] = '\0';
    }

    for (int i = 0; i < nseen; i++) {
        if (strcmp(seen[i], name) == 0) {
            return 0;
        }
    }

    if (nseen < TN_SEEN_MAX) {
        str_copy(seen[nseen++], TN_NAME_MAX, name);
    }

    texneed_text(is_file, name, msg, cap);

    if (effect != NULL) {
        char tail[200];
        size_t used = strlen(msg);

        snprintf(tail, sizeof tail, ".  %s", effect);

        if (used < cap) {
            str_copy(msg + used, cap - used, tail);
        }
    }

    return 1;
}
