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

/* preview.c - F12, Print, Preview through LaTeX and the DVI viewer. */
#include "util.h"
#include "preview.h"
#include "printjob.h"
#include "latex.h"
#include "perr.h"
#include "pvcore.h"
#include "pvcache.h"
#include "term.h"
#include "ui.h"
#include "filemenu.h"
#include "widgets.h"
#include "log.h"
#include "vars.h"
#include "printcli.h"
#include "fileops.h"
#include "build_type.h"
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>

#define PANEL_W 50

typedef struct {
    char dir[1024]; /* The temporary directory, or empty. */
    PvJob job;
    pid_t viewer;
} Run;


/*
 * Stop the child programs, delete the files and the directory, put the
 * signal handlers back.  When a signal stopped the preview, the signal is
 * raised again, so that the program ends as it would have.
 */
static void
finish(Run *r)
{
    pv_sig_set(0, 0);
    pv_job_kill(&r->job);

    if (r->viewer > 0) {
        int st;

        kill(-r->viewer, SIGKILL);
        waitpid(r->viewer, &st, 0);
        r->viewer = 0;
    }

    if (r->dir[0] != '\0') {
        pv_rmtree(r->dir);
        r->dir[0] = '\0';
    }

    pv_sig_release();
}


/*
 * Draw the panel with the stage, the page and the gauge.  title is the
 * title of the box and last the text of the stage after LaTeX; extra, when
 * it is not NULL, replaces the hint on the last line.
 */
void
preview_panel(const char *title, const char *last, const PvProg *p,
              const char *extra)
{
    char line[128];
    int cols;
    int rows;
    int w;
    int x;
    int y;
    int gw;
    int fill;
    int pc = pv_prog_percent(p);

    w_base();
    cols = term_cols();
    rows = term_rows();
    w = PANEL_W < cols - 2 ? PANEL_W : cols - 2;
    x = (cols - w) / 2;
    y = rows / 2 - 4;
    box(x, y, w, 9, title);

    if (p->stage == PV_WRITING) {
        snprintf(line, sizeof line, "Writing");
    } else if (p->stage == PV_LATEX) {
        snprintf(line, sizeof line, "Running LaTeX (pass %d)", p->pass);
    } else {
        snprintf(line, sizeof line, "%s", last);
    }

    term_puts(x + 3, y + 2, line, TA_BOLD);

    if (p->stage == PV_LATEX) {
        int about;
        int total = pv_prog_total(p, &about);

        snprintf(line, sizeof line, about != 0 ? "Page %d of about %d" :
                                                 "Page %d of %d",
                 p->pages, total);
        term_puts(x + 3, y + 3, line, 0);

        if (p->pass > 1) {
            term_puts(x + 3, y + 7, "Another pass, for the references.",
                      TA_DIM);
        }
    }

    gw = w > 16 ? w - 12 : 4;
    fill = gw * pc / 100;
    term_put(x + 3, y + 5, '[', 0);

    for (int i = 0; i < gw; i++) {
        term_put(x + 4 + i, y + 5, i < fill ? 0xDB : 0xB0, 0);
    }

    term_put(x + 4 + gw, y + 5, ']', 0);
    snprintf(line, sizeof line, "%3d%%", pc);
    term_puts(x + 6 + gw, y + 5, line, 0);

    if (extra != NULL) {
        term_puts(x + 3, y + 7, extra, TA_DIM);
    } else if (p->pass <= 1) {
        term_puts(x + 3, y + 7, "Esc cancels", TA_DIM);
    }

    term_cursor(0, 0, 0);
    term_present();
}


static void
draw_panel(const PvProg *p, const char *extra)
{
    preview_panel("Preview", "Starting viewer", p, extra);
}


/* The directory of the document, or "." for a document with no name. */
void
preview_docdir(const Editor *e, char *out, size_t cap)
{
    const char *path = e->doc->path;
    const char *sl = path != NULL ? strrchr(path, '/') : NULL;

    if (sl == NULL) {
        str_copy(out, cap, ".");
    } else if (sl == path) {
        str_copy(out, cap, "/");
    } else {
        size_t n = lsz(sl - path);

        n = n < cap - 1 ? n : cap - 1;
        memcpy(out, path, n);
        out[n] = '\0';
    }
}


/* Write the bytes of the part of the document as a .DOC file, for strprint. */
static int
write_part(const uint8_t *buf, size_t len, const char *path)
{
    FILE *f = fopen(path, "wb");
    int ok;

    if (f == NULL) {
        return -1;
    }

    ok = fwrite(buf, 1, len, f) == len;
    ok = fclose(f) == 0 && ok != 0;

    return ok != 0 ? 0 : -1;
}


/*
 * What the viewer told the Editor in the report file: the number of things
 * that it could not show (note) and of the failures (fail), and the text of
 * the first line.  The viewer never writes to the console, so this is the
 * way that the user learns of them.
 */
typedef struct {
    int notes;
    int fails;
    char first[160];
} ViewerReport;


/* The words that end a message of the viewer when the run has a log. */
#define LOG_POINTER "; details in the log of the run"


/* Appends the first len bytes of text to line, never beyond cap bytes. */
static void
line_put(char *line, int cap, int *n, const char *text, int len)
{
    int room = cap - *n;

    if (len > room) {
        len = room;
    }

    if (len > 0) {
        memcpy(line + *n, text, (size_t) len);
        *n += len;
    }
}


/*
 * Writes the message line for a problem of the viewer: the lead (what the
 * line said before, or nothing), a semicolon, what the viewer could not do,
 * a colon and the text that the viewer gave (the middle), then, when the run
 * has a log, the pointer to it.  Without a log the line is written whole
 * and the screen clips it.  With the pointer, a line that is too long for
 * the screen loses the end of the middle first; when the middle would be very short
 * it is left out; then the lead is shortened to Preview done; and last the
 * end of what.  The pointer is never cut.
 */
static void
viewer_message(Editor *e, const char *lead, const char *what,
               const char *middle)
{
    const char *tail = log_run_active() != 0 ? LOG_POINTER : "";
    int avail = term_cols() - 1;
    int cap = isz(sizeof e->msg) - 1;
    int nl = slen(lead);
    int nw = slen(what);
    int nm = slen(middle);
    int nt = slen(tail);
    int sep = nl > 0 ? 2 : 0;
    int room;
    int n = 0;
    char line[sizeof e->msg];

    if (nt == 0 || avail > cap) {
        avail = cap;
    }

    if (avail < nt + 1) {
        avail = nt + 1;
    }

    if (nl + sep + nw + nt > avail && nl > 12) {
        nl = 12;
    }

    if (nl + sep + nw + nt > avail) {
        nw = avail - nt - nl - sep;
        nm = 0;
    }

    room = avail - nl - sep - nw - nt - 2;

    if (nm > 0 && room < 8 && nt > 0) {
        nm = 0;
    } else if (nm > 0 && room < 1) {
        nm = 0;
    }

    line_put(line, cap, &n, lead, nl);

    if (nl > 0) {
        line_put(line, cap, &n, "; ", 2);
    }

    line_put(line, cap, &n, what, nw);

    if (nm > 0) {
        line_put(line, cap, &n, ": ", 2);

        if (nm <= room) {
            line_put(line, cap, &n, middle, nm);
        } else if (nt > 0) {
            line_put(line, cap, &n, middle, room - 3);
            line_put(line, cap, &n, "...", 3);
        } else {
            line_put(line, cap, &n, middle, room);
        }
    }

    line_put(line, cap, &n, tail, nt);
    line[n] = '\0';
    ed_msg(e, "%s", line);
}


static void
read_viewer_report(const char *path, ViewerReport *vr)
{
    char line[1400];
    FILE *f = fopen(path, "r");

    memset(vr, 0, sizeof *vr);

    if (f == NULL) {
        return;
    }

    while (fgets(line, sizeof line, f) != NULL) {
        char *text = NULL;
        size_t n = strlen(line);

        if (n > 0 && line[n - 1] == '\n') {
            line[n - 1] = '\0';
        }

        if (strncmp(line, "note: ", 6) == 0) {
            vr->notes++;
            text = line + 6;
        } else if (strncmp(line, "fail: ", 6) == 0) {
            vr->fails++;
            text = line + 6;
        }

        if (text != NULL && vr->first[0] == '\0') {
            str_copy(vr->first, sizeof vr->first, text);
        }
    }

    fclose(f);
}


/*
 * The viewers that are open (docs/PREVIEW-OPEN.txt).  A viewer is a program of
 * its own with a control socket in a private directory; a second Preview of
 * the same document (the key: the real path and the key of the panel) asks
 * the open viewer to show the new pages, so that the Editor starts one
 * viewer for a document and is not blocked while it is open.
 */
#define VIEW_MAX 8
#define VIEW_READY_S 30
#define VIEW_REPLY_MS 5000
#define VIEW_KEY_LEN 16
#define VIEW_NAME_MAX 100

typedef struct {
    int used;
    pid_t pid; /* The viewer that this Editor started (to reap), or 0. */
    char key[VIEW_KEY_LEN + 1];
    char sock[256];
    const void *doc; /* The document of the pages: only compared. */
    unsigned gen; /* The change counter of the document at the preview. */
    int stale_sent;
    unsigned long age;

    /* What is needed to make the part again (docs/AUTO-PREVIEW.txt). */
    int akind; /* PA_NONE when the viewer cannot follow the text. */
    unsigned asid; /* The Block.sid of the block or the headline. */
    int atitle;
    char afrom[64];
    char ato[64];
    int aerror_log;
    char awm[LATEX_WATERMARK_MAX + 1];
    int adark;
    char apkey[256];

    /* The clock of the automatic run. */
    long run_ms; /* How long the last run took, in milliseconds. */
    int running; /* 1 while an automatic run is going. */
    PvJob job;
    char dir[1024]; /* The directory of the run that goes. */
    long start_ms;
    unsigned start_gen; /* The change counter of the copy of the run. */
    char out[1024]; /* The first output of the Printer, for the log. */
    size_t nout;
    int failed; /* 1: the text of failed_gen was tried and is not run again. */
    unsigned failed_gen;
    int auto_fails; /* The automatic runs that failed one after the other. */
    int auto_off; /* 1: the automatic Preview of this viewer is off. */
} OpenView;

static OpenView views[VIEW_MAX];
static unsigned long view_clock;
static int wait_mode; /* 1: the Preview of --preview waits for the viewer. */


/*
 * With 1 the Preview waits until the viewer ends and uses no control socket:
 * the preview mode of the Editor (--preview) has no editing screen, so there
 * is nothing to go on with and the program returns when the Viewer is closed.
 */
void
preview_set_wait(int on)
{
    wait_mode = on;
}


/* The directory part of a path, "/" for a file in the root. */
static void
dir_of(const char *path, char *out, size_t cap)
{
    const char *sl = strrchr(path, '/');

    if (sl == NULL) {
        str_copy(out, cap, ".");
    } else if (sl == path) {
        str_copy(out, cap, "/");
    } else {
        size_t n = lsz(sl - path);

        n = n < cap - 1 ? n : cap - 1;
        memcpy(out, path, n);
        out[n] = '\0';
    }
}


/*
 * The private directory of the viewer sockets: $STRATA_VIEW_DIR, else
 * $XDG_RUNTIME_DIR/strata-view, else /tmp/strata-view-UID; made with the
 * mode 0700.  It must be a directory (not a link) of the user and closed to
 * the others.  Returns 0, or -1 with the reason in why.
 */
static int
view_dir(char *out, size_t cap, char *why, size_t wcap)
{
    const char *over = getenv("STRATA_VIEW_DIR");
    const char *xdg = getenv("XDG_RUNTIME_DIR");
    struct stat st;
    uid_t uid = getuid();

    if (over != NULL && over[0] == '/') {
        str_copy(out, cap, over);
    } else if (xdg != NULL && xdg[0] == '/') {
        snprintf(out, cap, "%s/strata-view", xdg);
    } else {
        snprintf(out, cap, "/tmp/strata-view-%u", uid);
    }

    /* The name of a socket must fit an address. */
    if (strlen(out) + 2 + VIEW_KEY_LEN + 5 > VIEW_NAME_MAX) {
        snprintf(out, cap, "/tmp/strata-view-%u", uid);
    }

    if (mkdir(out, 0700) != 0 && errno != EEXIST) {
        snprintf(why, wcap, "%s: %s", out, strerror(errno));

        return -1;
    }

    if (lstat(out, &st) != 0 || S_ISDIR(st.st_mode) == 0 ||
        st.st_uid != uid || (st.st_mode & 077) != 0) {
        snprintf(why, wcap, "%s is not a directory of yours closed to "
                 "others", out);

        return -1;
    }

    return 0;
}


/* The key of the viewer of this document and this kind of part. */
static void
view_key(Editor *e, const char *docpath, const char *pkey,
         char out[VIEW_KEY_LEN + 1])
{
    PvcHash h;
    char hex[PVC_HEX];
    char id[96];
    const void *doc = e->doc;

    pvc_hash_init(&h);

    if (docpath != NULL) {
        pvc_hash_add(&h, docpath, strlen(docpath));
    } else {
        snprintf(id, sizeof id, "unnamed %d %p", getpid(), doc);
        pvc_hash_add(&h, id, strlen(id));
    }

    pvc_hash_add(&h, "\0", 1);
    pvc_hash_add(&h, pkey, strlen(pkey));
    pvc_hash_hex(&h, hex);
    memcpy(out, hex, VIEW_KEY_LEN);
    out[VIEW_KEY_LEN] = '\0';
}


/*
 * One request to a viewer, one line in and one line out.  Returns 0 and the
 * reply (without the new line), -1 when nothing listens at the socket and -2
 * when the viewer does not answer in time.
 */
static int
view_request(const char *sock, const char *line, char *reply, size_t cap,
             int ms)
{
    union {
        struct sockaddr_un un;
        struct sockaddr any;
    } sa;
    size_t n = 0;
    size_t left = strlen(line);
    const char *p = line;
    int fd;
    int got_nl = 0;

    if (strlen(sock) >= sizeof sa.un.sun_path) {
        return -1;
    }

    fd = socket(AF_UNIX, SOCK_STREAM, 0);

    if (fd < 0) {
        return -1;
    }

    fcntl(fd, F_SETFD, FD_CLOEXEC);
    memset(&sa, 0, sizeof sa);
    sa.un.sun_family = AF_UNIX;
    str_copy(sa.un.sun_path, sizeof sa.un.sun_path, sock);

    if (connect(fd, &sa.any, sizeof sa.un) != 0) {
        close(fd);

        return -1;
    }

    while (left > 0) {
        ssize_t k = write(fd, p, left);

        if (k <= 0) {
            close(fd);

            return -2;
        }

        p += k;
        left -= lsz(k);
    }

    if (write(fd, "\n", 1) != 1) {
        close(fd);

        return -2;
    }

    reply[0] = '\0';

    while (n + 1 < cap && got_nl == 0) {
        struct pollfd pf;
        char ch;

        pf.fd = fd;
        pf.events = POLLIN;
        pf.revents = 0;

        if (poll(&pf, 1, ms) <= 0 || read(fd, &ch, 1) != 1) {
            break;
        }

        if (ch == '\n') {
            got_nl = 1;
        } else {
            reply[n++] = ch;
        }
    }

    reply[n] = '\0';
    close(fd);

    return got_nl != 0 ? 0 : -2;
}


/* Defined with the automatic run, below. */
static void
auto_abort(OpenView *v);


/* Forget a viewer that is gone. */
static void
view_forget(OpenView *v)
{
    auto_abort(v);

    if (v->pid > 0) {
        int st;

        waitpid(v->pid, &st, WNOHANG);
    }

    memset(v, 0, sizeof *v);
}


/* Defined with the automatic run, below. */
static void
auto_note_spec(OpenView *v);


/* The record of a key, or NULL. */
static OpenView *
view_find(const char *key)
{
    for (int i = 0; i < VIEW_MAX; i++) {
        if (views[i].used != 0 && strcmp(views[i].key, key) == 0) {
            return &views[i];
        }
    }

    return NULL;
}


/* A free record: the oldest one is given up when all are used. */
static OpenView *
view_slot(void)
{
    OpenView *old = &views[0];

    for (int i = 0; i < VIEW_MAX; i++) {
        if (views[i].used == 0) {
            return &views[i];
        }

        if (views[i].age < old->age) {
            old = &views[i];
        }
    }

    view_forget(old);

    return old;
}


/* The time that an ending viewer is given before the next harder step. */
#define VIEW_END_MS 1500
#define VIEW_TERM_MS 1000
#define VIEW_QUIT_MS 300


/*
 * Waits at most ms milliseconds for the viewer that this Editor started to
 * end.  Returns 1 when it has ended and is reaped, 0 when it is still there.
 */
static int
view_wait_end(const OpenView *v, int ms)
{
    for (int t = 0; t <= ms; t += 10) {
        int st;

        if (waitpid(v->pid, &st, WNOHANG) != 0) {
            return 1;
        }

        poll(NULL, 0, 10);
    }

    return 0;
}


/*
 * The Editor ends: the viewers that it opened end with it (W150, section 1 of
 * docs/PREVIEW-OPEN.txt).  Every viewer that this Editor started is asked to
 * end by the request QUIT, all of them at once.  One that has not ended in
 * VIEW_END_MS gets SIGTERM, and one that is still there after VIEW_TERM_MS
 * gets SIGKILL.  A signal goes only to a child that has not been reaped yet,
 * so the number of a process that ended and was given to another one is
 * never used.  A viewer of another Editor has no process number in the table
 * and is not touched.  The automatic run that is going is stopped too.
 */
void
preview_end_all(void)
{
    char reply[64];

    for (int i = 0; i < VIEW_MAX; i++) {
        OpenView *v = &views[i];

        if (v->used == 0) {
            continue;
        }

        auto_abort(v);

        if (v->pid > 0) {
            view_request(v->sock, "QUIT", reply, sizeof reply,
                         VIEW_QUIT_MS);
        }
    }

    for (int i = 0; i < VIEW_MAX; i++) {
        OpenView *v = &views[i];
        int st;

        if (v->used != 0 && v->pid > 0 && view_wait_end(v, VIEW_END_MS) == 0) {
            kill(-v->pid, SIGTERM);

            if (view_wait_end(v, VIEW_TERM_MS) == 0) {
                kill(-v->pid, SIGKILL);
                waitpid(v->pid, &st, 0);
            }
        }
    }

    memset(views, 0, sizeof views);
}


/*
 * The same for a signal that ends the Editor: only calls that are safe in a
 * signal handler are used.  Each viewer that this Editor started and that is
 * not reaped gets SIGTERM, which the Viewer answers by removing what it owns
 * and ending; the Printer of a run that is going is stopped.
 */
void
preview_signal_end(void)
{
    for (int i = 0; i < VIEW_MAX; i++) {
        pid_t pid = views[i].used != 0 ? views[i].pid : 0;
        pid_t job = views[i].used != 0 ? views[i].job.pid : 0;

        if (pid > 0 && waitpid(pid, NULL, WNOHANG) == 0) {
            kill(-pid, SIGTERM);
        }

        if (job > 0) {
            kill(-job, SIGKILL);
        }
    }
}


/* Remember the viewer of a document and the state of the pages it shows. */
static void
view_note(Editor *e, const char *key, const char *sock, pid_t pid)
{
    static int exit_hooked;
    OpenView *v = view_find(key);

    if (exit_hooked == 0) {
        /* Every end of the program through exit() ends the viewers. */
        exit_hooked = 1;
        atexit(preview_end_all);
    }

    if (v == NULL) {
        v = view_slot();
        memset(v, 0, sizeof *v);
        v->used = 1;
        str_copy(v->key, sizeof v->key, key);
        str_copy(v->sock, sizeof v->sock, sock);
    }

    if (pid > 0) {
        v->pid = pid;
    }

    v->doc = e->doc;
    v->gen = e->doc->gen;
    v->stale_sent = 0;
    v->age = ++view_clock;
    v->failed = 0;
    v->auto_fails = 0;
    v->auto_off = 0;
    auto_note_spec(v);
}


static long auto_input_ms; /* When the text last changed. */
static const void *auto_chg_doc; /* The document whose change is tracked. */
static unsigned auto_chg_gen; /* Its change counter at the last look. */

static long
auto_now(void);


/*
 * The idle time of the automatic Preview is the time since the text last
 * changed: keys that only move the cursor, scroll or search do not restart it.
 */
static void
auto_track(const Editor *e)
{
    if (e->doc != auto_chg_doc || e->doc->gen != auto_chg_gen) {
        auto_chg_doc = e->doc;
        auto_chg_gen = e->doc->gen;
        auto_input_ms = auto_now();
    }
}


/*
 * Called after each key: reaps the viewers that this Editor started and that
 * have ended, and tells a viewer that the document of its pages was changed
 * (once).  Nothing is done while no viewer is known.
 */
void
preview_note_edit(Editor *e)
{
    auto_track(e);

    for (int i = 0; i < VIEW_MAX; i++) {
        OpenView *v = &views[i];
        char reply[64];
        int rc;

        if (v->used == 0) {
            continue;
        }

        if (v->pid > 0) {
            int st;

            if (waitpid(v->pid, &st, WNOHANG) == v->pid) {
                auto_abort(v);
                memset(v, 0, sizeof *v);

                continue;
            }
        }

        if (v->doc != e->doc || v->stale_sent != 0 || v->gen == e->doc->gen) {
            continue;
        }

        rc = view_request(v->sock, "STALE", reply, sizeof reply, 500);

        if (rc == -1) {
            view_forget(v);
        } else {
            v->stale_sent = 1;
        }
    }
}


/* Copy the files of a directory (one level) to another; 0, or -1. */
static int
copy_pages(const char *from, const char *to)
{
    DIR *dp = opendir(from);
    struct dirent *de;
    int rc = 0;

    if (dp == NULL) {
        return -1;
    }

    while ((de = readdir(dp)) != NULL && rc == 0) {
        char src[1200];
        char dst[1200];
        char buf[16384];
        struct stat st;
        int in;
        int out;
        ssize_t got;

        if (de->d_name[0] == '.') {
            continue;
        }

        path_join(src, sizeof src, from, de->d_name);
        path_join(dst, sizeof dst, to, de->d_name);

        if (lstat(src, &st) != 0 || S_ISREG(st.st_mode) == 0) {
            continue;
        }

        in = open(src, O_RDONLY);
        out = open(dst, O_WRONLY | O_CREAT | O_EXCL, 0600);

        if (in < 0 || out < 0) {
            rc = -1;
        }

        while (rc == 0 && (got = read(in, buf, sizeof buf)) > 0) {
            if (write(out, buf, lsz(got)) != got) {
                rc = -1;
            }
        }

        if (in >= 0) {
            close(in);
        }

        if (out >= 0 && close(out) != 0) {
            rc = -1;
        }
    }

    closedir(dp);

    return rc;
}


/*
 * Start the viewer on the file and wait until its window is open (the line
 * that it writes to the descriptor ready) or it ends.  The viewer runs in a
 * session of its own, so that it stays when the terminal or the Editor goes.
 * Returns 0 when the window is open, the exit status of a viewer that ended
 * at once (a viewer that has no control socket, as a test double, ends
 * after it showed the file), 127 when it could not run, -1 when a signal
 * stopped the wait and -2 after a message was given.
 */
static int
start_viewer(Editor *e, Run *r, const char *viewer, const char *dvi,
             const char *report, const char *sock, const char *own,
             pid_t *pid_out)
{
    int gui = term_is_gui();
    int rd[2];
    int status = 0;
    pid_t pid;
    time_t t0 = time(NULL);
    char line[4];
    int ready = 0;

    if (pipe(rd) != 0) {
        return 127;
    }

    pid = fork();

    if (pid == 0) {
        char *vargv[12 + VARS_ARGC];
        char a_view[1024];
        char a_dvi[1100];
        char a_opt[] = "--report";
        char a_report[1200];
        char a_ctl[] = "--control";
        char a_sock[256];
        char a_own_o[] = "--own";
        char a_own[1100];
        char a_fd_o[] = "--ready-fd";
        char a_fd[16];
        int n;
        int null = open("/dev/null", O_RDWR);

        setsid();

        if (null >= 0) {
            dup2(null, 0);
            dup2(null, 1);
            dup2(null, 2);
        }

        for (int fd = 3; fd < 256; fd++) {
            if (fd != rd[1]) {
                close(fd);
            }
        }

        str_copy(a_view, sizeof a_view, viewer);
        str_copy(a_dvi, sizeof a_dvi, dvi);
        str_copy(a_report, sizeof a_report, report);
        str_copy(a_sock, sizeof a_sock, sock);
        str_copy(a_own, sizeof a_own, own);
        snprintf(a_fd, sizeof a_fd, "%d", rd[1]);
        vargv[0] = a_view;
        vargv[1] = a_dvi;
        vargv[2] = a_opt;
        vargv[3] = a_report;
        n = 4;

        /* A viewer that is waited for needs no socket and says nothing. */
        if (sock[0] != '\0') {
            vargv[n++] = a_ctl;
            vargv[n++] = a_sock;
            vargv[n++] = a_own_o;
            vargv[n++] = a_own;
            vargv[n++] = a_fd_o;
            vargv[n++] = a_fd;
        }

        /*
         * The variables of the run follow the options.  The list of
         * arguments must end after them: vars_args overwrites the place
         * where a terminator was written before, so the end of the list
         * is written at the place that it returns.
         */
        n = vars_args(vars_process(), vargv, n, 12 + VARS_ARGC);
        vargv[n] = NULL;
        execv(a_view, vargv);
        _exit(127);
    }

    close(rd[1]);

    if (pid < 0) {
        close(rd[0]);

        return 127;
    }

    setpgid(pid, pid);
    r->viewer = pid;
    pv_sig_set(0, pid);

    for (;;) {
        struct pollfd pf;
        pid_t w = waitpid(pid, &status, WNOHANG);

        if (w == pid) {
            /* It ended before its window was open: or at once, as a double. */
            r->viewer = 0;
            break;
        }

        if (pv_sig_caught() != 0) {
            status = -1;

            break;
        }

        pf.fd = rd[0];
        pf.events = POLLIN;
        pf.revents = 0;

        if (poll(&pf, 1, 50) > 0 && read(rd[0], line, 1) == 1) {
            ready = 1;
            r->viewer = 0;
            break;
        }

        if (gui != 0) {
            term_idle();
        }

        if (sock[0] != '\0' && time(NULL) - t0 > VIEW_READY_S) {
            kill(-pid, SIGTERM);
            waitpid(pid, &status, 0);
            r->viewer = 0;
            ed_msg(e, "Preview: the viewer did not open its window in %d "
                   "seconds", VIEW_READY_S);
            pv_sig_set(0, 0);
            close(rd[0]);

            return -2;
        }
    }

    pv_sig_set(0, 0);
    close(rd[0]);

    if (ready != 0) {
        *pid_out = pid;

        return 0;
    }

    if (status == -1) {
        return -1;
    }

    return WIFEXITED(status) ? WEXITSTATUS(status) : 128;
}


/*
 * Show the pages in a viewer: the one that is open for this document when
 * there is one (the request OPEN), else a new one.  The pages are in the
 * directory of dvi (the directory of the run, or of a cache entry).  The
 * viewer owns the directory that it is given and removes it when it is
 * replaced or ends; the directory of a run is given away (r->dir is
 * emptied), and the pages of a cache entry are copied first, because the
 * entry may be replaced.  The result is that of start_viewer.
 */
static int
show_in_viewer(Editor *e, Run *r, const char *viewer, const char *dvi,
               int cached, const char *docpath, const char *pkey,
               char *report, size_t rcap)
{
    char vd[128];
    char why[300];
    char key[VIEW_KEY_LEN + 1];
    char sock[256];
    char own[1024];
    char shown[1100];
    char cmd[3600];
    char reply[1300];
    OpenView *v;
    pid_t pid = 0;
    int rc;
    int copied = 0;

    if (wait_mode != 0) {
        path_join(report, rcap, r->dir, "viewer.txt");

        return start_viewer(e, r, viewer, dvi, report, "", "", &pid);
    }

    if (view_dir(vd, sizeof vd, why, sizeof why) != 0) {
        log_error("stred: the directory for the viewer sockets is not safe: "
                  "%s", why);
        ed_msg(e, "Preview: the directory for the viewer sockets is not "
               "private");

        return -2;
    }

    view_key(e, docpath, pkey, key);
    snprintf(sock, sizeof sock, "%s/v%s.sock", vd, key);

    if (cached != 0) {
        char from[1024];

        dir_of(dvi, from, sizeof from);

        if (pv_mkdtemp(own, sizeof own) != 0 || copy_pages(from, own) != 0) {
            ed_msg(e, "Preview: cannot copy the pages for the viewer: %s",
                   strerror(errno));

            if (own[0] != '\0') {
                pv_rmtree(own);
            }

            return -2;
        }

        copied = 1;
        path_join(shown, sizeof shown, own, "preview.dvi");
    } else {
        str_copy(own, sizeof own, r->dir);
        str_copy(shown, sizeof shown, dvi);
    }

    path_join(report, rcap, own, "viewer.txt");
    snprintf(cmd, sizeof cmd, "OPEN\t%s\t%s\t%s", shown, own, report);
    rc = view_request(sock, cmd, reply, sizeof reply, VIEW_REPLY_MS);

    if (rc == 0 && strncmp(reply, "OK", 2) == 0) {
        view_note(e, key, sock, 0);

        if (copied == 0) {
            r->dir[0] = '\0';
        }

        log_note("stred: the viewer that is open for %s shows the new pages "
                 "(%s)", docpath != NULL ? docpath : "the document with no "
                 "name", reply);

        return 0;
    }

    if (rc != -1) {
        ed_msg(e, "Preview: the viewer cannot show the new pages: %s",
               rc == 0 ? (strncmp(reply, "ERR ", 4) == 0 ? reply + 4 : reply) :
               "it did not answer");

        if (copied != 0) {
            pv_rmtree(own);
        }

        return -2;
    }

    /* Nobody listens: a socket file that was left is removed. */
    unlink(sock);
    v = view_find(key);

    if (v != NULL) {
        view_forget(v);
    }

    rc = start_viewer(e, r, viewer, shown, report, sock, own, &pid);

    /* A viewer that ended at once, with status 0, has nothing to own. */
    if (rc == 0 && pid > 0) {
        view_note(e, key, sock, pid);

        if (copied == 0) {
            r->dir[0] = '\0';
        }

        return 0;
    }

    if (copied != 0) {
        pv_rmtree(own);
    }

    return rc;
}


/* Tell why latex failed, in the message line. */
static void
say_failure(Editor *e, const PvProg *p, int status)
{
    if (p->err1[0] != '\0') {
        ed_msg(e, "LaTeX failed: %s %s", p->err1, p->err2);
    } else if (p->note[0] != '\0') {
        ed_msg(e, "Preview failed: %s", p->note);
    } else {
        ed_msg(e, "Preview failed (strprint ended with status %d)", status);
    }
}


/*
 * Read the faults of the run: from the error file, else from the progress
 * channel.  With faults they are returned there (for the items of the
 * document, as text for a run that has no document to mark); else they
 * become Print Error markers.  Returns how many faults, or -1 when the run
 * told nothing about the document; *errors is how many of them are errors
 * (the rest are warnings).
 */
static int
take_faults(Editor *e, const char *errfile, const PvProg *prog,
            const Doc *part, DiagList *faults, int run, int *errors)
{
    DiagList l;
    int complete = 0;
    int status = -1;
    int warnings = 0;
    int n;

    diag_list_init(&l);

    if (diag_file_read(errfile, &l, &complete, &status) != 0 ||
        complete == 0) {
        diag_list_clear(&l);
        diag_list_set(&l, prog->diag, prog->ndiag, prog->ndiag_dropped);
        status = l.n > 0 ? 4 : -1;
    }

    if (status != 0 && status != 3 && status != 4) {
        diag_list_free(&l);

        return -1;
    }

    n = l.n;
    diag_counts(&l, errors, &warnings);

    if (faults != NULL) {
        diag_remap(&l, part, e->doc);
        diag_list_free(faults);
        *faults = l;

        return n;
    }

    perr_apply(e, run, l.v, l.n, part);
    diag_list_free(&l);

    return n;
}


/*
 * The words for the message line: "no print errors", or "2 print errors",
 * with "PRINT FAILED" in front when some of them are errors.
 */
static const char *
faults_summary(int n, int errors)
{
    static char text[96];

    if (n <= 0) {
        return "no print errors";
    }

    snprintf(text, sizeof text, "%s%d print error%s (Ctrl-F8 finds the next)",
             errors > 0 ? "PRINT FAILED, " : "", n, n == 1 ? "" : "s");

    return text;
}


/* 1: the pages of a failed preview carry the banner. */
static int banner_on = 1;


void
preview_set_banner(int on)
{
    banner_on = on != 0;
}


/* The kind of part and the fields of the panel, for the fingerprint. */
static char part_key[256];

/* The text of the watermark of the next preview, or empty. */
static char watermark_text[LATEX_WATERMARK_MAX + 1];

/* The darkness of the watermark of the next preview, percent of black. */
static int watermark_darkness = LATEX_WM_DARKNESS_DEFAULT;


void
preview_set_watermark(const char *text)
{
    str_copy(watermark_text, sizeof watermark_text, text != NULL ? text : "");
}


void
preview_set_watermark_darkness(int percent)
{
    watermark_darkness = percent;
}


void
preview_set_key(const char *key)
{
    str_copy(part_key, sizeof part_key, key != NULL ? key : "");
}



/*
 * The automatic Preview (docs/AUTO-PREVIEW.txt).  A viewer that is open and
 * out of date is made current again by the Editor in the background, once
 * the Editor has been idle for longer than the last run of that viewer took
 * (never less than the floor).  The run is made on a copy of the part, in
 * the Printer, and is followed in the event loop of the Editor; it is
 * discarded in silence when it fails.
 */
#define AUTO_FLOOR_MS 2000L
#define AUTO_TICK_MS 100
#define AUTO_FAIL_MAX 10

static int auto_enabled = 1;

/* How the next explicit Preview makes its part. */
static int spec_kind;
static unsigned spec_sid;
static int spec_title;
static int spec_error_log = 1;
static char spec_from[64];
static char spec_to[64];


/* A positive number of the environment, or def. */
static long
auto_env(const char *name, long def)
{
    const char *s = getenv(name);
    char *end;
    long v;

    if (s == NULL || s[0] == '\0') {
        return def;
    }

    v = strtol(s, &end, 10);

    return (*end == '\0' && v > 0) ? v : def;
}


/*
 * The time in milliseconds.  A debug build lets a test drive the clock: when
 * STRATA_TEST_AUTOCLOCK names a file that holds a number, that number is the
 * time.
 */
static long
auto_now(void)
{
    struct timespec ts;

    if (strata_debug != 0) {
        const char *file = getenv("STRATA_TEST_AUTOCLOCK");

        if (file != NULL && file[0] != '\0') {
            FILE *f = fopen(file, "r");
            long v = -1;

            if (f != NULL) {
                if (fscanf(f, "%ld", &v) != 1) {
                    v = -1;
                }

                fclose(f);
            }

            if (v >= 0) {
                return v;
            }
        }
    }

    clock_gettime(CLOCK_MONOTONIC, &ts);

    return ts.tv_sec * 1000L + ts.tv_nsec / 1000000L;
}


/* One line for the test of a debug build: the state at the end of a tick. */
static void
auto_trace(long now, const char *what)
{
    const char *file;
    FILE *f;

    if (strata_debug == 0) {
        return;
    }

    file = getenv("STRATA_TEST_AUTOLOG");

    if (file == NULL || file[0] == '\0') {
        return;
    }

    f = fopen(file, "a");

    if (f != NULL) {
        fprintf(f, "%s clock=%ld\n", what, now);
        fclose(f);
    }
}


void
preview_auto_enable(int on)
{
    auto_enabled = on != 0 && getenv("STRATA_NO_AUTOPREVIEW") == NULL;
}


void
preview_set_auto(int kind, unsigned sid, int title, const char *from,
                 const char *to, int error_log)
{
    spec_kind = kind;
    spec_error_log = error_log;
    spec_sid = sid;
    spec_title = title;
    str_copy(spec_from, sizeof spec_from, from != NULL ? from : "");
    str_copy(spec_to, sizeof spec_to, to != NULL ? to : "");
}


/* Remember what makes the part again, for the viewer that was just shown. */
static void
auto_note_spec(OpenView *v)
{
    v->akind = spec_kind;
    v->asid = spec_sid;
    v->atitle = spec_title;
    str_copy(v->afrom, sizeof v->afrom, spec_from);
    str_copy(v->ato, sizeof v->ato, spec_to);
    v->aerror_log = spec_error_log;
    str_copy(v->awm, sizeof v->awm, watermark_text);
    v->adark = watermark_darkness;
    str_copy(v->apkey, sizeof v->apkey, part_key);
}


/* Stop the run of a viewer and remove what it made; nothing is shown. */
static void
auto_abort(OpenView *v)
{
    if (v->running == 0) {
        return;
    }

    pv_job_kill(&v->job);
    pv_job_close(&v->job);

    if (v->dir[0] != '\0') {
        pv_rmtree(v->dir);
    }

    v->dir[0] = '\0';
    v->running = 0;
}


/* The item of the block or the headline that has this identity, or -1. */
static int
auto_find_item(const Doc *d, unsigned sid)
{
    if (sid == 0) {
        return -1;
    }

    for (int i = 0; i < d->nitems; i++) {
        if (d->items[i].blk != NULL && d->items[i].blk->sid == sid) {
            return i;
        }
    }

    return -1;
}


/*
 * Make the part of the viewer again from the document by the rule of the
 * explicit Preview.  Returns 0, or -1 when it cannot be found.
 */
static int
auto_part(Editor *e, const OpenView *v, Doc *part)
{
    char err[160];
    int item;

    if (v->akind == PA_DOCUMENT) {
        return print_part(e->doc, 0, 0, v->atitle, v->afrom, v->ato, part,
                          err, sizeof err);
    }

    item = auto_find_item(e->doc, v->asid);

    if (item < 0) {
        return -1;
    }

    if (v->akind == PA_BLOCK) {
        return doc_part_block(e->doc, item, part);
    }

    return doc_part_current(e->doc, item, part);
}


/* 1 when the viewer may be made current again at some time. */
static int
auto_eligible(Editor *e, const OpenView *v)
{
    if (auto_enabled == 0 || wait_mode != 0 || v->used == 0 ||
        v->akind == PA_NONE || v->doc != e->doc || v->running != 0) {
        return 0;
    }

    if (v->gen == e->doc->gen || v->auto_off != 0) {
        return 0;
    }

    return v->failed == 0 || v->failed_gen != e->doc->gen;
}


/* The idle time that a viewer needs before its run starts. */
static long
auto_threshold(const OpenView *v)
{
    long floor_ms = auto_env("STRATA_AUTOPREVIEW_FLOOR_MS", AUTO_FLOOR_MS);

    return v->run_ms > floor_ms ? v->run_ms : floor_ms;
}


/*
 * The run of a viewer failed: the text of this change counter is not run
 * again.  After AUTO_FAIL_MAX failures one after the other the automatic
 * Preview of this viewer is off until the next Preview that a person asks for.
 */
static void
auto_failed(OpenView *v, unsigned gen)
{
    v->failed = 1;
    v->failed_gen = gen;
    v->auto_fails++;

    if (v->auto_fails >= AUTO_FAIL_MAX && v->auto_off == 0) {
        v->auto_off = 1;
        log_note("stred: the automatic preview of the viewer %s is off: %d "
                 "runs failed one after the other; a Preview that you ask "
                 "for turns it on again", v->key, v->auto_fails);
    }
}


/* Start the run of a viewer on a copy of its part; 0, or -1 for none. */
static int
auto_start(Editor *e, OpenView *v, long now)
{
    Doc part;
    char strprint[1024];
    char partdoc[1100];
    char dvi[1100];
    char errfile[1200];
    char docdir[1024];
    char workdir[PATH_MAX];
    char srcpath[PATH_MAX];
    char wmdark[16];
    char a_dvi[] = "--dvi";
    char a_o[] = "-o";
    char a_docdir[] = "--docdir";
    char a_workdir[] = "--workingdir";
    char a_srcpath[] = "--source-path";
    char a_errors[] = "--errors";
    char a_nolog[] = "--no-error-log";
    char a_nobanner[] = "--no-banner";
    char a_watermark[] = "--watermark";
    char a_wmdark[] = "--watermark-darkness";
    char *argv[22 + VARS_ARGC];
    uint8_t *bytes;
    size_t nbytes;
    int n = 0;
    int rc;

    if (auto_part(e, v, &part) != 0) {
        auto_failed(v, e->doc->gen);
        log_note("stred: the automatic preview of the viewer %s cannot find "
                 "its part in the document again: the viewer stays out of "
                 "date", v->key);

        return -1;
    }

    if (pv_find_prog("STRATA_STRPRINT", "strprint", strprint,
                     sizeof strprint) != 0 ||
        pv_mkdtemp(v->dir, sizeof v->dir) != 0) {
        doc_part_free(&part);
        v->dir[0] = '\0';
        auto_failed(v, e->doc->gen);

        return -1;
    }

    bytes = doc_serialize(&part, &nbytes);
    doc_part_free(&part);
    path_join(partdoc, sizeof partdoc, v->dir, "part.doc");
    path_join(dvi, sizeof dvi, v->dir, "preview.dvi");
    path_join(errfile, sizeof errfile, v->dir, "errors.txt");
    preview_docdir(e, docdir, sizeof docdir);
    str_copy(workdir, sizeof workdir, filemenu_workdir(e));

    if (e->doc->path != NULL) {
        pj_full_path(e->doc->path, srcpath, sizeof srcpath);
    } else {
        srcpath[0] = '\0';
    }

    rc = write_part(bytes, nbytes, partdoc);
    free(bytes);

    if (rc != 0) {
        pv_rmtree(v->dir);
        v->dir[0] = '\0';
        auto_failed(v, e->doc->gen);

        return -1;
    }

    argv[n++] = strprint;
    argv[n++] = partdoc;
    argv[n++] = a_dvi;
    argv[n++] = a_o;
    argv[n++] = dvi;
    argv[n++] = a_docdir;
    argv[n++] = docdir;
    argv[n++] = a_workdir;
    argv[n++] = workdir;
    argv[n++] = a_srcpath;
    argv[n++] = srcpath;
    argv[n++] = a_errors;
    argv[n++] = errfile;

    if (v->aerror_log == 0) {
        argv[n++] = a_nolog;
    }

    if (banner_on == 0) {
        argv[n++] = a_nobanner;
    }

    if (v->awm[0] != '\0') {
        snprintf(wmdark, sizeof wmdark, "%d", v->adark);
        argv[n++] = a_watermark;
        argv[n++] = v->awm;
        argv[n++] = a_wmdark;
        argv[n++] = wmdark;
    }

    n = vars_args(vars_process(), argv, n, 21 + VARS_ARGC);
    argv[n] = NULL;
    memset(&v->job, 0, sizeof v->job);
    v->job.fd = -1;

    if (pv_job_start(&v->job, argv, v->dir) != 0) {
        pv_rmtree(v->dir);
        v->dir[0] = '\0';
        auto_failed(v, e->doc->gen);

        return -1;
    }

    v->running = 1;
    v->start_ms = now;
    v->start_gen = e->doc->gen;
    v->nout = 0;
    v->out[0] = '\0';

    log_note("stred: automatic preview of %s started (change counter %u)",
             e->doc->path != NULL ? e->doc->path : "the document with no name",
             v->start_gen);

    return 0;
}


/* The run failed: nothing is shown, the text is not tried again. */
static void
auto_fail(OpenView *v, const char *why)
{
    log_error("stred: the automatic preview of the viewer %s failed and was "
              "discarded: %s%s%s", v->key, why, v->nout > 0 ?
              "; output of the Printer: " : "", v->out);
    pv_rmtree(v->dir);
    v->dir[0] = '\0';
    auto_failed(v, v->start_gen);
    auto_trace(auto_now(), "failed");
}


/* The Printer of an automatic run has ended: show its pages, or discard. */
static void
auto_finish(Editor *e, OpenView *v, long now)
{
    char dvi[1100];
    char report[1200];
    char cmd[3600];
    char reply[1300];
    char why[80];
    int status = v->job.status;
    int rc;

    status = WIFEXITED(status) ? WEXITSTATUS(status) : -1;
    pv_job_close(&v->job);
    v->running = 0;
    path_join(dvi, sizeof dvi, v->dir, "preview.dvi");

    if ((status != 0 && status != 3 && status != 4) ||
        access(dvi, R_OK) != 0) {
        snprintf(why, sizeof why, "the Printer ended with status %d", status);
        auto_fail(v, why);

        return;
    }

    path_join(report, sizeof report, v->dir, "viewer.txt");
    snprintf(cmd, sizeof cmd, "OPEN\t%s\t%s\t%s", dvi, v->dir, report);
    rc = view_request(v->sock, cmd, reply, sizeof reply, VIEW_REPLY_MS);

    if (rc == 0 && strncmp(reply, "OK", 2) == 0) {
        v->dir[0] = '\0';
        v->gen = v->start_gen;
        v->stale_sent = 0;
        v->failed = 0;
        v->auto_fails = 0;
        v->run_ms = now - v->start_ms;
        v->age = ++view_clock;
        log_note("stred: the viewer %s shows the pages of the automatic "
                 "preview (%s, %ld ms)", v->key, reply, v->run_ms);

        /* The text changed during the run: the new pages are out of date. */
        if (v->doc == e->doc && e->doc->gen != v->gen) {
            if (view_request(v->sock, "STALE", reply, sizeof reply, 500) ==
                0) {
                v->stale_sent = 1;
            }
        }

        return;
    }

    if (rc == -1) {
        pv_rmtree(v->dir);
        v->dir[0] = '\0';
        view_forget(v);

        return;
    }

    snprintf(why, sizeof why, "the viewer did not take the pages");
    auto_fail(v, why);
}


/* Read what the Printer wrote; the first bytes are kept for the log. */
static void
auto_drain(OpenView *v)
{
    char buf[512];
    long got;

    while ((got = pv_job_read(&v->job, buf, sizeof buf)) > 0) {
        size_t room = sizeof v->out - 1 - v->nout;
        size_t take = lsz(got) < room ? lsz(got) : room;

        memcpy(v->out + v->nout, buf, take);
        v->nout += take;
        v->out[v->nout] = '\0';
    }
}


/* The state of the runs, for the event loop: see docs/AUTO-PREVIEW.txt. */
void
preview_auto_poll(Editor *e)
{
    long now;
    int running = 0;

    auto_track(e);
    now = auto_now();

    for (int i = 0; i < VIEW_MAX; i++) {
        OpenView *v = &views[i];

        if (v->used == 0 || v->running == 0) {
            continue;
        }

        if (v->doc != e->doc || auto_enabled == 0) {
            auto_abort(v);

            continue;
        }

        auto_drain(v);

        if (pv_job_done(&v->job) != 0) {
            auto_drain(v);
            auto_finish(e, v, now);

            continue;
        }

        running++;
    }

    for (int i = 0; i < VIEW_MAX; i++) {
        OpenView *v = &views[i];
        int st;

        if (v->used != 0 && v->pid > 0 && waitpid(v->pid, &st, WNOHANG) ==
            v->pid) {
            auto_abort(v);
            memset(v, 0, sizeof *v);

            continue;
        }

        if (auto_eligible(e, v) == 0 || now - auto_input_ms <=
                                        auto_threshold(v)) {
            continue;
        }

        if (auto_start(e, v, now) == 0) {
            running++;
        }
    }

    auto_trace(now, running > 0 ? "tick running" : "tick idle");
}


int
preview_auto_wait_ms(Editor *e)
{
    int best = -1;
    long now;

    /* A test that drives the clock gets a tick whatever the state is. */
    if (strata_debug != 0 && getenv("STRATA_TEST_AUTOCLOCK") != NULL) {
        return AUTO_TICK_MS;
    }

    if (auto_enabled == 0) {
        return -1;
    }

    now = auto_now();

    for (int i = 0; i < VIEW_MAX; i++) {
        const OpenView *v = &views[i];
        int left;

        if (v->used == 0) {
            continue;
        }

        if (v->running != 0) {
            left = AUTO_TICK_MS;
        } else if (auto_eligible(e, v) != 0) {
            long rest = auto_threshold(v) - (now - auto_input_ms) + 1;

            /* A driven clock does not pass by itself: the tick finds it. */
            if (rest < AUTO_TICK_MS || strata_debug != 0) {
                rest = AUTO_TICK_MS;
            }

            if (rest > 1000) {
                rest = 1000;
            }

            left = isz(lsz(rest));
        } else {
            continue;
        }

        if (best < 0 || left < best) {
            best = left;
        }
    }

    return best;
}


void
preview_auto_stop(void)
{
    for (int i = 0; i < VIEW_MAX; i++) {
        auto_abort(&views[i]);
    }
}


/*
 * The names that the Printer leaves in the work directory and that are not
 * pages of the preview.
 */
static const char *const not_pages[] = {"part.doc", "errors.txt",
                                        "viewer.txt"};


void
preview_run(Editor *e, Doc *part, int error_log, DiagList *faults)
{
    Run r;
    PvProg prog;
    char strprint[1024];
    char viewer[1024];
    char dvi[1100];
    char partdoc[1100];
    char docdir[1024];
    char workdir[PATH_MAX];
    char buf[4096];
    char *argv[22 + VARS_ARGC];
    char errfile[1200];
    char srcpath[PATH_MAX];
    char a_srcpath[] = "--source-path";
    char a_errors[] = "--errors";
    int nfaults = 0;
    int nerrors = 0;
    char a_dvi[] = "--dvi";
    char a_o[] = "-o";
    char a_progress[] = "--progress";
    char a_docdir[] = "--docdir";
    char a_workdir[] = "--workingdir";
    char a_nolog[] = "--no-error-log";
    char a_nobanner[] = "--no-banner";
    char a_watermark[] = "--watermark";
    char a_wmdark[] = "--watermark-darkness";
    char a_wmdarkv[16];
    int n = 0;
    int status = 0;
    int cancelled = 0;
    int estimate;
    int viewer_status;
    char report[1200];
    ViewerReport vr;
    uint8_t *bytes;
    size_t nbytes;
    int nfixed;
    int cached = 0;
    char fp[PVC_HEX];
    char cdir[PATH_MAX];
    const char *docpath;

    memset(&r, 0, sizeof r);
    r.job.fd = -1;

    /* An explicit Preview replaces the runs that go in the background. */
    preview_auto_stop();

    if (pv_find_prog("STRATA_STRPRINT", "strprint", strprint,
                     sizeof strprint) != 0) {
        popup_msg("Preview", "Preview needs strprint: it was not found next "
                             "to stred or in the system "
                             "folders.");

        return;
    }

    if (pv_find_prog("STRATA_DVIVIEW", "dviview", viewer, sizeof viewer) !=
        0) {
        popup_msg("Preview", "Preview needs the viewer dviview: it was not "
                             "found next to stred or in the system "
                             "folders.  STRATA_DVIVIEW "
                             "names it.");

        return;
    }

    if (getenv("STRATA_DVIVIEW") == NULL) {
        const char *display = getenv("DISPLAY");

        if (display == NULL || display[0] == '\0') {
            popup_msg("Preview", "Preview needs an X display: DISPLAY is not "
                                 "set.  Run stred under X, or use the X11 "
                                 "version.");

            return;
        }
    }

    if (pv_mkdtemp(r.dir, sizeof r.dir) != 0) {
        ed_msg(e, "Preview: cannot make a temporary directory: %s",
               strerror(errno));

        return;
    }

    pv_sig_hook();
    path_join(partdoc, sizeof partdoc, r.dir, "part.doc");
    path_join(dvi, sizeof dvi, r.dir, "preview.dvi");
    preview_docdir(e, docdir, sizeof docdir);
    str_copy(workdir, sizeof workdir, filemenu_workdir(e));
    estimate = latex_estimate_pages(part);
    pv_prog_init(&prog, estimate);
    draw_panel(&prog, NULL);

    bytes = doc_serialize(part, &nbytes);

    if (write_part(bytes, nbytes, partdoc) != 0) {
        free(bytes);
        ed_msg(e, "Preview: cannot write in %s", r.dir);
        finish(&r);

        return;
    }

    argv[n++] = strprint;
    argv[n++] = partdoc;
    argv[n++] = a_dvi;
    argv[n++] = a_o;
    argv[n++] = dvi;
    argv[n++] = a_progress;
    argv[n++] = a_docdir;
    argv[n++] = docdir;
    argv[n++] = a_workdir;
    argv[n++] = workdir;

    /* The markers Filename and Pathname are those of the real document. */
    if (e->doc->path != NULL) {
        pj_full_path(e->doc->path, srcpath, sizeof srcpath);
    } else {
        srcpath[0] = '\0';
    }

    argv[n++] = a_srcpath;
    argv[n++] = srcpath;
    path_join(errfile, sizeof errfile, r.dir, "errors.txt");
    argv[n++] = a_errors;
    argv[n++] = errfile;

    if (error_log == 0) {
        argv[n++] = a_nolog;
    }

    if (banner_on == 0) {
        argv[n++] = a_nobanner;
    }

    if (watermark_text[0] != '\0') {
        argv[n++] = a_watermark;
        argv[n++] = watermark_text;
        snprintf(a_wmdarkv, sizeof a_wmdarkv, "%d", watermark_darkness);
        argv[n++] = a_wmdark;
        argv[n++] = a_wmdarkv;
    }

    nfixed = n;
    n = vars_args(vars_process(), argv, n, 21 + VARS_ARGC);
    argv[n] = NULL;

    /*
     * The fingerprint decides whether the pages of the last preview of the
     * document are still the pages of this one.  A cache that cannot be read
     * or written is never an error of the preview.
     */
    docpath = e->doc->path != NULL ? srcpath : NULL;
    fp[0] = '\0';

    if (pvc_enabled() != 0) {
        PvcInput in;
        const char *extra[VARS_ARGC + 1];

        memset(&in, 0, sizeof in);
        in.bytes = bytes;
        in.len = nbytes;
        in.part = part;
        in.docpath = docpath;
        in.docdir = docdir;
        in.workdir = workdir;
        in.srcpath = srcpath;
        in.key = part_key;
        in.strprint = strprint;
        in.error_log = error_log;
        in.banner = banner_on;

        for (int i = nfixed; i < n; i++) {
            extra[i - nfixed] = argv[i];
        }

        in.extra = extra;
        in.nextra = n - nfixed;
        pvc_fingerprint(&in, fp);
        cached = pvc_lookup(docpath, fp, cdir, sizeof cdir);
    }

    free(bytes);

    if (cached != 0) {
        /* The same fingerprint: the pages are those of the last preview. */
        path_join(dvi, sizeof dvi, cdir, "preview.dvi");
        log_note("stred: nothing changed since the last preview of %s "
                 "(fingerprint %.12s): the Printer was not run and the "
                 "pages come from %s", docpath != NULL ? docpath :
                 "the document with no name", fp, cdir);

        if (faults != NULL) {
            diag_list_free(faults);
        } else {
            perr_apply(e, PERR_RUN_PREVIEW, NULL, 0, part);
        }
    }

    if (cached == 0) {
        if (pv_job_start(&r.job, argv, r.dir) != 0) {
            ed_msg(e, "Preview: cannot start strprint: %s", strerror(errno));
            finish(&r);

            return;
        }

        pv_sig_set(r.job.pid, 0);

        for (;;) {
            int changed = 0;
            long got;
            int k;

            if (pv_sig_caught() != 0) {
                finish(&r);

                return;
            }

            while ((got = pv_job_read(&r.job, buf, sizeof buf)) > 0) {
                changed |= pv_prog_feed(&prog, buf, usz(isz(lsz(got))));
            }

            /*
             * The end: strprint has ended (and with it whatever it started).
             * What it wrote last is still in the pipe.
             */
            if (pv_job_done(&r.job) != 0) {
                while ((got = pv_job_read(&r.job, buf, sizeof buf)) > 0) {
                    pv_prog_feed(&prog, buf, usz(isz(lsz(got))));
                }

                status = r.job.status;
                break;
            }

            if (changed != 0) {
                draw_panel(&prog, NULL);
            }

            k = term_getkey(50);

            if (k == K_ESC) {
                cancelled = 1;
                break;
            }

            if (k == K_RESIZE) {
                draw_panel(&prog, NULL);
            }
        }

        if (cancelled != 0) {
            ed_msg(e, "Preview cancelled");
            finish(&r);

            return;
        }

        status = WIFEXITED(status) ? WEXITSTATUS(status) : -1;

        /*
         * The errors of the document come in the file that strprint wrote (the
         * lines of the progress channel are the second choice).  They are
         * kept whether or not a file was made, but a run that did not get as
         * far as the document changes nothing.
         */
        nfaults = take_faults(e, errfile, &prog, part, faults, PERR_RUN_PREVIEW,
                              &nerrors);

        /* 3: made in spite of errors of LaTeX; 4: made, with diagnostics. */
        if ((status != 0 && status != 3 && status != 4) ||
            access(dvi, R_OK) != 0) {
            log_error("stred: the preview cannot be shown: the Printer ended "
                      "with status %d and the DVI file %s is %s", status, dvi,
                      access(dvi, R_OK) == 0 ? "there" : "missing");
            say_failure(e, &prog, status);
            finish(&r);

            return;
        }
    }

    /*
     * A run of the Printer that ended without errors and without print
     * errors is kept for the next preview of the same document.
     */
    if (cached == 0 && fp[0] != '\0' && status == 0 && nfaults == 0) {
        pvc_store(docpath, fp, r.dir, "preview.dvi", not_pages,
                  isz(sizeof not_pages / sizeof not_pages[0]), nfaults);
        log_note("stred: the pages of the preview of %s were kept in the "
                 "cache (fingerprint %.12s)", docpath != NULL ? docpath :
                 "the document with no name", fp);
    }

    prog.stage = PV_VIEWER;
    draw_panel(&prog, cached != 0 ? "Nothing changed: the pages are shown at "
                                    "once." :
                                    "The viewer shows the pages.");
    viewer_status = show_in_viewer(e, &r, viewer, dvi, cached, docpath,
                                   part_key, report, sizeof report);

    if (viewer_status == -2) {
        finish(&r);

        return;
    }

    read_viewer_report(report, &vr);
    log_note("stred: the viewer ended with status %d, %d things it could not "
             "show and %d failures", viewer_status, vr.notes, vr.fails);

    if (pv_sig_caught() != 0) {
        finish(&r);

        return;
    }

    if (viewer_status == 127) {
        ed_msg(e, "Preview: cannot run the viewer %s", viewer);
    } else if (viewer_status != 0 || vr.fails > 0) {
        viewer_message(e, "", "Preview: the viewer failed",
                       vr.first[0] != '\0' ? vr.first :
                       "it ended with an error");
    } else if (prog.err1[0] != '\0') {
        ed_msg(e, "PRINT FAILED: Preview shown in spite of errors of "
               "LaTeX: %s %s",
               prog.err1, prog.err2);
    } else if (cached != 0) {
        ed_msg(e, "Preview done: nothing changed since the last preview, no "
               "print errors");
    } else {
        ed_msg(e, "Preview done");
    }

    finish(&r);

    if (nfaults >= 0 && strcmp(e->msg, "Preview done") == 0) {
        ed_msg(e, "Preview done: %s", faults_summary(nfaults, nerrors));
    }

    if (vr.notes > 0 && strncmp(e->msg, "Preview done", 12) == 0) {
        char lead[160];
        char what[64];

        str_copy(lead, sizeof lead, e->msg);
        snprintf(what, sizeof what, "the viewer could not show %d thing%s",
                 vr.notes, vr.notes == 1 ? "" : "s");
        viewer_message(e, lead, what, vr.first);
    }
}
