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
 * The platform interface (platform.h) on NetBSD.  Programs and libraries of
 * packages are under /usr/pkg and the X Window System of the base system is
 * under /usr/X11R7.
 */
#include "platform.h"
#include <sys/types.h>
#include <sys/param.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/sysctl.h>
#include <errno.h>
#include <glob.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

/* The packages come first: /usr/bin/lp belongs to the old print system. */
const char *const platform_program_dirs[] = {
    "/usr/pkg/bin", "/usr/bin",       "/bin",          "/usr/pkg/sbin",
    "/usr/sbin",    "/usr/X11R7/bin", "/usr/local/bin", NULL};
const char *const platform_viewer_dirs[] = {"/usr/pkg/bin", "/usr/local/bin",
                                            "/usr/bin", "/bin", NULL};
const char platform_viewer_dirs_text[] =
    "/usr/pkg/bin, /usr/local/bin, /usr/bin or /bin";
const char platform_texlive_root[] = "/usr/local/texlive";
const char platform_path_tail[] = ":/usr/pkg/bin:/usr/bin:/bin:/usr/local/bin";
const char *const platform_share_dirs[] = {"/usr/local/share/strata",
                                           "/usr/pkg/share/strata", NULL};
const char platform_example_viewer[] = "/usr/pkg/bin/evince";
const char platform_lpadmin[] = "/usr/pkg/sbin/lpadmin";
const char platform_lpinfo[] = "/usr/pkg/sbin/lpinfo";
const char platform_spell_install[] =
    "Install the packages hunspell and hunspell-en_US (or aspell and "
    "aspell-en)";

/* The data of the thesaurus comes with the package of LibreOffice. */
const char platform_thesaurus_package[] = "libreoffice";


void
platform_init(const char *argv0)
{
    (void) argv0;
}


long
platform_self_path(char *out, size_t cap)
{
    int mib[4] = {CTL_KERN, KERN_PROC_ARGS, -1, KERN_PROC_PATHNAME};
    char raw[PATH_MAX];
    char real[PATH_MAX];
    size_t len = sizeof raw;
    size_t n;

    if (cap == 0) {
        return -1;
    }

    out[0] = '\0';

    /* The kernel gives the name that was run, links not followed. */
    if (sysctl(mib, 4, raw, &len, NULL, 0) != 0 ||
        realpath(raw, real) == NULL) {
        return -1;
    }

    n = strlen(real);

    if (n >= cap) {
        return -1;
    }

    memcpy(out, real, n + 1);

    return (long) n;
}


void
platform_close_from(int first)
{
    (void) closefrom(first);
}


int
platform_thesaurus_dir(char *out, size_t cap)
{
    glob_t found;
    int n = -1;

    /* The name of the folder holds the version of LibreOffice. */
    if (glob("/usr/pkg/libreoffice*/lib/libreoffice/share/extensions/dict-en",
             0, NULL, &found) != 0) {
        return -1;
    }

    if (found.gl_pathc > 0) {
        n = snprintf(out, cap, "%s", found.gl_pathv[found.gl_pathc - 1]);
    }

    globfree(&found);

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
    char where[8] = "";
    size_t i;

    for (i = 0; i + 1 < sizeof where && region[i] != '\0'; i++) {
        where[i] = region[i];

        if (where[i] >= 'a' && where[i] <= 'z') {
            where[i] = (char) (where[i] - 'a' + 'A');
        }
    }

    where[i] = '\0';

    if (where[0] == '\0' && strcmp(language, "en") == 0) {
        snprintf(where, sizeof where, "%s", "US");
    }

    /* Portuguese has two packages of aspell and none of hunspell. */
    if (strcmp(language, "pt") == 0) {
        if (is_aspell == 0) {
            return 0;
        }

        snprintf(out, cap, "aspell-pt_%s",
                 strcmp(where, "BR") == 0 ? "BR" : "PT");

        return 1;
    }

    /*
     * The other packages of aspell, and two of hunspell, are named for the
     * language alone.
     */
    if (is_aspell != 0 || where[0] == '\0' || strcmp(language, "de") == 0 ||
        strcmp(language, "ar") == 0) {
        snprintf(out, cap, "%s-%s", is_aspell != 0 ? "aspell" : "hunspell",
                 language);
    } else {
        snprintf(out, cap, "hunspell-%s_%s", language, where);
    }

    return 1;
}


int
platform_abstract_sockets(void)
{
    return 0;
}


int
platform_output_holds_exit(void)
{
    return 1;
}


void
platform_send_datagram(int fd, const void *buf, size_t n)
{
    const struct timespec pause = {0, 1000000L};
    int tries = 0;

    /*
     * A full receive queue gives ENOBUFS here and does not make the sender
     * wait, so the sender waits itself, for about a second at most.
     */
    while (send(fd, buf, n, MSG_NOSIGNAL) < 0) {
        if (errno == ENOBUFS && tries < 1000) {
            tries++;
            (void) nanosleep(&pause, NULL);
        } else if (errno != EINTR) {
            break;
        }
    }
}


long
platform_rss_kb(void)
{
    int mib[6] = {CTL_KERN, KERN_PROC2, KERN_PROC_PID, 0,
                  (int) sizeof(struct kinfo_proc2), 1};
    struct kinfo_proc2 info;
    size_t len = sizeof info;

    mib[3] = (int) getpid();

    if (sysctl(mib, 6, &info, &len, NULL, 0) != 0 || len < sizeof info) {
        return -1;
    }

    return (long) info.p_vm_rssize * (sysconf(_SC_PAGESIZE) / 1024);
}


long
platform_peak_rss_kb(void)
{
    struct rusage use;

    if (getrusage(RUSAGE_SELF, &use) != 0) {
        return -1;
    }

    return use.ru_maxrss;
}


size_t
platform_heap_in_use(void)
{
    return 0;
}


/* NetBSD does not tell the size of a block of malloc. */
size_t
platform_usable_size(void *p)
{
    (void) p;

    return 0;
}
