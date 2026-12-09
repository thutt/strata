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
 * The platform interface (platform.h) for FreeBSD; the names of packages are
 * those of its package manager pkg.  /proc is not mounted on FreeBSD.
 */
#include "platform.h"
#include <sys/param.h>
#include <sys/types.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/sysctl.h>
#include <sys/resource.h>
#include <sys/user.h>
#include <errno.h>
#include <malloc_np.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

/* How often a message is offered again while the receiver is full. */
#define SEND_TRIES 2000

/* The folders of the packages come before those of the base system. */
const char *const platform_program_dirs[] = {"/usr/local/bin", "/usr/bin",
                                             "/bin", "/usr/local/sbin",
                                             "/usr/sbin", NULL};
const char *const platform_viewer_dirs[] = {"/usr/local/bin", "/usr/bin",
                                            "/bin", NULL};
const char platform_viewer_dirs_text[] = "/usr/local/bin, /usr/bin or /bin";
const char platform_texlive_root[] = "/usr/local/texlive";
const char platform_path_tail[] = ":/usr/local/bin:/usr/bin:/bin";
const char *const platform_share_dirs[] = {"/usr/local/share/strata",
                                           "/usr/share/strata", NULL};
const char platform_example_viewer[] = "/usr/local/bin/evince";
const char platform_lpadmin[] = "/usr/local/sbin/lpadmin";
const char platform_lpinfo[] = "/usr/local/sbin/lpinfo";
const char platform_spell_install[] =
    "Install the packages hunspell and en-hunspell (or aspell and "
    "en-aspell)";
const char platform_thesaurus_package[] = "en-mythes";


void
platform_init(const char *argv0)
{
    (void) argv0;
}


long
platform_self_path(char *out, size_t cap)
{
    int mib[4] = {CTL_KERN, KERN_PROC, KERN_PROC_PATHNAME, -1};
    size_t n = cap;

    if (cap == 0) {
        return -1;
    }

    if (sysctl(mib, 4, out, &n, NULL, 0) != 0 || n <= 1) {
        out[0] = '\0';

        return -1;
    }

    /* The length that the system gives includes the final zero byte. */
    return (long) strlen(out);
}


void
platform_close_from(int first)
{
    closefrom(first);
}


int
platform_thesaurus_dir(char *out, size_t cap)
{
    int n = snprintf(out, cap, "%s", "/usr/local/share/mythes");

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
    /* The packages are named by the language alone, such as de-hunspell. */
    (void) region;
    snprintf(out, cap, "%s-%s", language,
             is_aspell != 0 ? "aspell" : "hunspell");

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


/* FreeBSD can lose the messages of a connected datagram socket that are not
   read yet when the sender ends, so each message is sent by a socket of its
   own to the address of the log. */
void
platform_send_datagram(int fd, const void *buf, size_t n)
{
    static const struct timespec rest = {0, 1000000};
    union {
        struct sockaddr sa;
        struct sockaddr_un un;
    } to;
    socklen_t len = sizeof to;
    int out;

    memset(&to, 0, sizeof to);

    if (getpeername(fd, &to.sa, &len) != 0) {
        return;
    }

    out = socket(AF_UNIX, SOCK_DGRAM | SOCK_CLOEXEC, 0);

    if (out < 0) {
        return;
    }

    for (int i = 0; i < SEND_TRIES; i++) {
        if (sendto(out, buf, n, MSG_NOSIGNAL, &to.sa, len) >= 0) {
            break;
        }

        if (errno == ENOBUFS) {
            nanosleep(&rest, NULL);
        } else if (errno != EINTR) {
            break;
        }
    }

    close(out);
}


long
platform_rss_kb(void)
{
    int mib[4] = {CTL_KERN, KERN_PROC, KERN_PROC_PID, 0};
    struct kinfo_proc kp;
    size_t n = sizeof kp;

    mib[3] = getpid();

    if (sysctl(mib, 4, &kp, &n, NULL, 0) != 0) {
        return -1;
    }

    return kp.ki_rssize * (getpagesize() / 1024);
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
    uint64_t epoch = 1;
    size_t len = sizeof epoch;
    size_t used = 0;

    /* The figures of the allocator are refreshed first. */
    mallctl("epoch", &epoch, &len, &epoch, len);
    len = sizeof used;

    if (mallctl("stats.allocated", &used, &len, NULL, 0) != 0) {
        return 0;
    }

    return used;
}


size_t
platform_usable_size(void *p)
{
    return malloc_usable_size(p);
}
