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
 * The platform interface (platform.h) for OpenBSD; the names of packages are
 * those of its package tool pkg_add.  There is no /proc on OpenBSD, and the
 * system does not give the path of a running program.
 */
#include "platform.h"
#include <sys/types.h>
#include <sys/socket.h>
#include <sys/sysctl.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

/* How often a message is offered again while the receiver is full. */
#define SEND_TRIES 2000

/* The folder of the thesaurus data, which the package libreoffice holds. */
#define THESAURUS_DIR "/usr/local/lib/libreoffice/share/extensions/dict-en"

/* The path of the running program, found once by platform_init. */
static char self_path[PATH_MAX];

/* The folders of the packages come before those of the base system. */
const char *const platform_program_dirs[] = {"/usr/local/bin", "/usr/bin",
                                             "/bin", "/usr/local/sbin",
                                             "/usr/sbin", NULL};
const char *const platform_viewer_dirs[] = {"/usr/local/bin", "/usr/X11R6/bin",
                                            "/usr/bin", "/bin", NULL};
const char platform_viewer_dirs_text[] =
    "/usr/local/bin, /usr/X11R6/bin, /usr/bin or /bin";
const char platform_texlive_root[] = "/usr/local/texlive";
const char platform_path_tail[] = ":/usr/local/bin:/usr/bin:/bin";
const char *const platform_share_dirs[] = {"/usr/local/share/strata",
                                           "/usr/share/strata", NULL};
const char platform_example_viewer[] = "/usr/local/bin/evince";
const char platform_lpadmin[] = "/usr/local/sbin/lpadmin";
const char platform_lpinfo[] = "/usr/local/sbin/lpinfo";
const char platform_spell_install[] = "Install the package hunspell";
const char platform_thesaurus_package[] = "libreoffice";


/* Whether path names a file that can be executed; if so it is resolved. */
static int
take_program(const char *path)
{
    struct stat st;

    if (stat(path, &st) != 0 || S_ISREG(st.st_mode) == 0 ||
        access(path, X_OK) != 0) {
        return 0;
    }

    return realpath(path, self_path) != NULL;
}


/*
 * The path is worked out from argv[0] as the shell found the program: a name
 * with a slash is a path, any other name is searched for in PATH.  This is
 * done at the start, before the working directory can change.
 */
void
platform_init(const char *argv0)
{
    const char *path = getenv("PATH");

    self_path[0] = '\0';

    if (argv0 == NULL || *argv0 == '\0') {
        return;
    }

    if (strchr(argv0, '/') != NULL) {
        if (take_program(argv0) == 0) {
            self_path[0] = '\0';
        }

        return;
    }

    while (path != NULL) {
        const char *end = strchr(path, ':');
        size_t len = end != NULL ? (size_t) (end - path) : strlen(path);
        char full[PATH_MAX];
        int n;

        n = snprintf(full, sizeof full, "%.*s%s%s",
                     len < sizeof full ? (int) len : 0, path,
                     len > 0 ? "/" : "./", argv0);

        if (n > 0 && (size_t) n < sizeof full && take_program(full) != 0) {
            return;
        }

        path = end != NULL ? end + 1 : NULL;
    }

    self_path[0] = '\0';
}


long
platform_self_path(char *out, size_t cap)
{
    size_t n = strlen(self_path);

    if (cap == 0) {
        return -1;
    }

    if (n == 0 || n >= cap) {
        out[0] = '\0';

        return -1;
    }

    memcpy(out, self_path, n + 1);

    return (long) n;
}


void
platform_close_from(int first)
{
    closefrom(first);
}


int
platform_thesaurus_dir(char *out, size_t cap)
{
    int n = snprintf(out, cap, "%s", THESAURUS_DIR);

    return n > 0 && (size_t) n < cap ? 0 : -1;
}


/*
 * The package hunspell holds the American English dictionary under the name
 * "default".
 */
const char *
platform_dictionary(const char *lang)
{
    return strcmp(lang, "en_US") == 0 ? "default" : lang;
}


int
platform_dictionary_package(int is_aspell, const char *language,
                            const char *region, char *out, size_t cap)
{
    (void) region;

    /* The dictionaries of hunspell for other languages are of Mozilla. */
    if (is_aspell != 0) {
        snprintf(out, cap, "aspell-%s", language);
    } else if (strcmp(language, "en") == 0) {
        snprintf(out, cap, "hunspell");
    } else {
        snprintf(out, cap, "mozilla-dicts-%s", language);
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


/*
 * A datagram socket of OpenBSD does not make the sender wait when the
 * receiver is full: send fails with ENOBUFS, and the message is offered
 * again after a short rest.
 */
void
platform_send_datagram(int fd, const void *buf, size_t n)
{
    static const struct timespec rest = {0, 1000000};

    for (int i = 0; i < SEND_TRIES; i++) {
        if (send(fd, buf, n, MSG_NOSIGNAL) >= 0) {
            break;
        }

        if (errno == ENOBUFS) {
            nanosleep(&rest, NULL);
        } else if (errno != EINTR) {
            break;
        }
    }
}


long
platform_rss_kb(void)
{
    int mib[6] = {CTL_KERN, KERN_PROC, KERN_PROC_PID, 0,
                  sizeof(struct kinfo_proc), 1};
    struct kinfo_proc kp;
    size_t n = sizeof kp;

    mib[3] = getpid();

    if (sysctl(mib, 6, &kp, &n, NULL, 0) != 0 || n == 0) {
        return -1;
    }

    return (long) kp.p_vm_rssize * (getpagesize() / 1024);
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


/* The allocator of OpenBSD does not tell how much is in use. */
size_t
platform_heap_in_use(void)
{
    return 0;
}


size_t
platform_usable_size(void *p)
{
    (void) p;

    return 0;
}
