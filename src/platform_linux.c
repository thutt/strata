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
 * The platform interface (platform.h) for Linux; the names of packages are
 * those of Debian and Ubuntu.
 */
#include "platform.h"
#include <dirent.h>
#include <errno.h>
#include <malloc.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

const char *const platform_program_dirs[] = {"/usr/bin", "/bin",
                                             "/usr/local/bin", "/usr/sbin",
                                             NULL};
const char *const platform_viewer_dirs[] = {"/usr/bin", "/usr/local/bin",
                                            "/bin", NULL};
const char platform_viewer_dirs_text[] = "/usr/bin, /usr/local/bin or /bin";
const char platform_texlive_root[] = "/usr/local/texlive";
const char platform_path_tail[] = ":/usr/bin:/bin:/usr/local/bin";
const char *const platform_share_dirs[] = {"/usr/local/share/strata",
                                           "/usr/share/strata", NULL};
const char platform_example_viewer[] = "/usr/bin/evince";
const char platform_lpadmin[] = "/usr/sbin/lpadmin";
const char platform_lpinfo[] = "/usr/sbin/lpinfo";
const char platform_spell_install[] =
    "Install the packages hunspell and hunspell-en-us (or aspell and "
    "aspell-en)";
const char platform_thesaurus_package[] = "mythes-en-us";


void
platform_init(const char *argv0)
{
    (void) argv0;
}


long
platform_self_path(char *out, size_t cap)
{
    ssize_t n;

    if (cap == 0) {
        return -1;
    }

    n = readlink("/proc/self/exe", out, cap - 1);

    if (n <= 0) {
        out[0] = '\0';

        return -1;
    }

    out[n] = '\0';

    return n;
}


void
platform_close_from(int first)
{
    DIR *d = opendir("/proc/self/fd");

    if (d == NULL) {
        for (int fd = first; fd < 1024; fd++) {
            close(fd);
        }

        return;
    }

    int dfd = dirfd(d);
    struct dirent *e;

    while ((e = readdir(d)) != NULL) {
        int fd = atoi(e->d_name);

        if (fd >= first && fd != dfd) {
            close(fd);
        }
    }

    closedir(d);
}


int
platform_thesaurus_dir(char *out, size_t cap)
{
    int n = snprintf(out, cap, "%s", "/usr/share/mythes");

    return n > 0 && (size_t) n < cap ? 0 : -1;
}


const char *
platform_dictionary(const char *lang)
{
    return lang;
}


int
platform_dictionary_package(int is_aspell, const char *language,
                            const char *region, char *out, size_t cap)
{
    const char *checker = is_aspell != 0 ? "aspell" : "hunspell";
    const char *where = region;
    int with_region;

    /* Debian names the dictionaries of these languages by the region. */
    if (is_aspell == 0) {
        with_region = strcmp(language, "en") == 0 ||
                      strcmp(language, "de") == 0 ||
                      strcmp(language, "pt") == 0;
    } else {
        with_region = strcmp(language, "pt") == 0;
    }

    if (with_region == 0) {
        snprintf(out, cap, "%s-%s", checker, language);

        return 1;
    }

    if (*where == '\0') {
        where = "us";

        if (strcmp(language, "de") == 0) {
            where = "de";
        } else if (strcmp(language, "pt") == 0) {
            where = "br";
        }
    }

    snprintf(out, cap, "%s-%s-%s", checker, language, where);

    return 1;
}


int
platform_abstract_sockets(void)
{
    return 1;
}


int
platform_output_holds_exit(void)
{
    return 0;
}


void
platform_send_datagram(int fd, const void *buf, size_t n)
{
    while (send(fd, buf, n, MSG_NOSIGNAL) < 0) {
        if (errno != EINTR) {
            break;
        }
    }
}


/* Reads a number of kilobytes from a line of /proc/self/status. */
static long
status_kb(const char *key)
{
    char line[256];
    long v = -1;
    FILE *f = fopen("/proc/self/status", "r");

    if (f == NULL) {
        return -1;
    }

    while (fgets(line, sizeof line, f) != NULL) {
        size_t n = strlen(key);

        if (strncmp(line, key, n) == 0) {
            v = strtol(line + n, NULL, 10);

            break;
        }
    }

    fclose(f);

    return v;
}


long
platform_rss_kb(void)
{
    return status_kb("VmRSS:");
}


long
platform_peak_rss_kb(void)
{
    return status_kb("VmHWM:");
}


size_t
platform_heap_in_use(void)
{
    struct mallinfo2 mi = mallinfo2();

    return mi.uordblks + mi.hblkhd;
}


size_t
platform_usable_size(void *p)
{
    return malloc_usable_size(p);
}
