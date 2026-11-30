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
 * The control channel of the Viewer (docs/PREVIEW-OPEN.txt): a Unix stream
 * socket that the Editor uses to show new pages in a Viewer that is open,
 * the directory that the Viewer owns and removes, and the signal that the
 * window is open.  One request is one line; the reply is one line.
 */
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <unistd.h>

#include "dviview.h"

#define OWN_DEPTH 4
#define REQUEST_WAIT_MS 1000

static int listen_fd = -1;
static int conn_fd = -1;
static char sock_path[sizeof(((struct sockaddr_un *)0)->sun_path)];
static char own_dir[1024];


/* Returns 1 when something listens at the socket file, else 0. */
static int
socket_alive(const char *path)
{
    union {
        struct sockaddr_un un;
        struct sockaddr any;
    } sa;
    int fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    int alive;

    if (fd < 0) {
        return 0;
    }

    memset(&sa, 0, sizeof sa);
    sa.un.sun_family = AF_UNIX;
    strncpy(sa.un.sun_path, path, sizeof sa.un.sun_path - 1);
    alive = connect(fd, &sa.any, sizeof sa.un) == 0 ? 1 : 0;
    close(fd);

    return alive;
}


int
control_start(const char *path)
{
    union {
        struct sockaddr_un un;
        struct sockaddr any;
    } sa;
    mode_t old;
    int rc;

    if (strlen(path) >= sizeof sa.un.sun_path) {
        viewer_tell("fail", "the control socket name %s is too long", path);

        return -1;
    }

    if (socket_alive(path) != 0) {
        viewer_tell("fail", "another viewer listens at %s", path);

        return -1;
    }

    /*
     * A client that went away before the reply must not stop the viewer:
     * the write then fails with EPIPE and that is all.
     */
    signal(SIGPIPE, SIG_IGN);
    unlink(path);
    listen_fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);

    if (listen_fd < 0) {
        viewer_tell("fail", "cannot make a control socket: %s",
                    strerror(errno));

        return -1;
    }

    memset(&sa, 0, sizeof sa);
    sa.un.sun_family = AF_UNIX;
    strncpy(sa.un.sun_path, path, sizeof sa.un.sun_path - 1);
    old = umask(077);
    rc = bind(listen_fd, &sa.any, sizeof sa.un);
    umask(old);

    if (rc == 0) {
        rc = chmod(path, 0600);
    }

    if (rc != 0 || listen(listen_fd, 8) != 0) {
        viewer_tell("fail", "cannot listen at %s: %s", path,
                    strerror(errno));
        close(listen_fd);
        listen_fd = -1;

        return -1;
    }

    strncpy(sock_path, path, sizeof sock_path - 1);

    return 0;
}


int
control_fd(void)
{
    return listen_fd;
}


/*
 * Takes one waiting connection and reads its request line (without the new
 * line) into line.  Returns 1 when there is a request, else 0; a connection
 * that sends nothing in a second, or too much, gets the reply ERR.
 */
int
control_request(char *line, size_t cap)
{
    size_t n = 0;
    int c;

    if (listen_fd < 0) {
        return 0;
    }

    c = accept(listen_fd, NULL, NULL);

    if (c < 0) {
        return 0;
    }

    fcntl(c, F_SETFD, FD_CLOEXEC);

    conn_fd = c;

    while (n + 1 < cap) {
        struct pollfd pf;
        char ch;
        ssize_t k;

        pf.fd = c;
        pf.events = POLLIN;
        pf.revents = 0;

        if (poll(&pf, 1, REQUEST_WAIT_MS) <= 0) {
            break;
        }

        k = read(c, &ch, 1);

        if (k != 1) {
            break;
        }

        if (ch == '\n') {
            line[n] = '\0';

            return 1;
        }

        line[n++] = ch;
    }

    control_reply("ERR the request is not one line in time");

    return 0;
}


/* Writes the reply line and closes the connection. */
void
control_reply(const char *text)
{
    size_t n = strlen(text);
    ssize_t k;

    if (conn_fd < 0) {
        return;
    }

    k = write(conn_fd, text, n);
    k = k >= 0 ? write(conn_fd, "\n", 1) : k;
    (void)k;
    close(conn_fd);
    conn_fd = -1;
}


/* Closes the socket and removes its file: safe in a signal handler. */
void
control_stop(void)
{
    if (listen_fd >= 0) {
        close(listen_fd);
        listen_fd = -1;
    }

    if (sock_path[0] != '\0') {
        unlink(sock_path);
        sock_path[0] = '\0';
    }
}


/* Removes a directory tree without following links, at most OWN_DEPTH deep. */
static void
rm_tree(const char *path, int depth)
{
    DIR *d = opendir(path);
    struct dirent *de;

    if (d == NULL) {
        return;
    }

    while ((de = readdir(d)) != NULL) {
        char sub[1200];
        struct stat st;

        if (strcmp(de->d_name, ".") == 0 || strcmp(de->d_name, "..") == 0 ||
            strlen(path) + strlen(de->d_name) + 2 > sizeof sub) {
            continue;
        }

        strcpy(sub, path);
        strcat(sub, "/");
        strcat(sub, de->d_name);

        if (lstat(sub, &st) != 0) {
            continue;
        }

        if (S_ISDIR(st.st_mode) != 0 && depth < OWN_DEPTH) {
            rm_tree(sub, depth + 1);
            rmdir(sub);
        } else if (S_ISDIR(st.st_mode) == 0) {
            unlink(sub);
        }
    }

    closedir(d);
}


/*
 * Removes the directory that the Viewer owns, when there is one, it is a
 * directory (not a link) and its name begins with strpv. as the private
 * directories of Preview do.
 */
void
own_remove(void)
{
    const char *base = strrchr(own_dir, '/');
    struct stat st;

    if (own_dir[0] == '\0') {
        return;
    }

    base = base != NULL ? base + 1 : own_dir;

    if (strncmp(base, "strpv.", 6) == 0 && lstat(own_dir, &st) == 0 &&
        S_ISDIR(st.st_mode) != 0) {
        rm_tree(own_dir, 0);
        rmdir(own_dir);
    }

    own_dir[0] = '\0';
}


/* Copies a string and cuts it to fit; the result always ends in a nul. */
static void
copy_str(char *dst, size_t cap, const char *src)
{
    size_t n = strlen(src);

    if (n >= cap) {
        n = cap - 1;
    }

    memcpy(dst, src, n);
    dst[n] = '\0';
}


/* The directory to remove: the old one goes at once when there was one. */
void
own_set(const char *dir)
{
    char fresh[sizeof own_dir];

    copy_str(fresh, sizeof fresh, dir == NULL || strcmp(dir, "-") == 0 ?
             "" : dir);

    if (own_dir[0] != '\0' && strcmp(own_dir, fresh) != 0) {
        own_remove();
    }

    copy_str(own_dir, sizeof own_dir, fresh);
}


/* Writes the line R to the descriptor and closes it (the window is open). */
void
ready_signal(int fd)
{
    ssize_t k;

    if (fd < 0) {
        return;
    }

    k = write(fd, "R\n", 2);
    (void)k;
    close(fd);
}
