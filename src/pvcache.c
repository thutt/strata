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

/* pvcache.c - the fingerprint of a preview and the cache of its pages. */
#include "util.h"
#include "pvcache.h"
#include "build_type.h"
#include "config.h"
#include "include.h"
#include "latex.h"
#include "log.h"
#include "marker.h"
#include "sysprog.h"
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

/* The most of a file that is hashed by its contents (a larger one by size). */
#define CONTENT_LIMIT (1024L * 1024L)

/* The most of an included document that is hashed by its contents. */
#define INCLUDE_LIMIT (64L * 1024L * 1024L)

#define ENTRY_NAME 32
#define ENTRY_FILE "fingerprint"
#define ENTRY_HEAD "strata-preview-cache 1"


/* ----------------------------------------------------------------- SHA-256 */
static const uint32_t k256[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1,
    0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
    0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786,
    0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147,
    0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
    0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b,
    0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a,
    0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
    0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};


static uint32_t
rotr(uint32_t x, int n)
{
    return (x >> n) | (x << (32 - n));
}


/* Takes one block of 64 bytes. */
static void
sha_block(PvcHash *c, const uint8_t *p)
{
    uint32_t w[64];
    uint32_t a;
    uint32_t b;
    uint32_t cc;
    uint32_t d;
    uint32_t e;
    uint32_t f;
    uint32_t g;
    uint32_t h;

    for (int i = 0; i < 16; i++) {
        w[i] = ((uint32_t)p[4 * i] << 24) | ((uint32_t)p[4 * i + 1] << 16) |
               ((uint32_t)p[4 * i + 2] << 8) | (uint32_t)p[4 * i + 3];
    }

    for (int i = 16; i < 64; i++) {
        uint32_t s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^
                      (w[i - 15] >> 3);
        uint32_t s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^
                      (w[i - 2] >> 10);

        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }

    a = c->h[0];
    b = c->h[1];
    cc = c->h[2];
    d = c->h[3];
    e = c->h[4];
    f = c->h[5];
    g = c->h[6];
    h = c->h[7];

    for (int i = 0; i < 64; i++) {
        uint32_t s1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
        uint32_t ch = (e & f) ^ (~e & g);
        uint32_t t1 = h + s1 + ch + k256[i] + w[i];
        uint32_t s0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
        uint32_t mj = (a & b) ^ (a & cc) ^ (b & cc);
        uint32_t t2 = s0 + mj;

        h = g;
        g = f;
        f = e;
        e = d + t1;
        d = cc;
        cc = b;
        b = a;
        a = t1 + t2;
    }

    c->h[0] += a;
    c->h[1] += b;
    c->h[2] += cc;
    c->h[3] += d;
    c->h[4] += e;
    c->h[5] += f;
    c->h[6] += g;
    c->h[7] += h;
}


void
pvc_hash_init(PvcHash *c)
{
    static const uint32_t init[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372,
                                     0xa54ff53a, 0x510e527f, 0x9b05688c,
                                     0x1f83d9ab, 0x5be0cd19};

    memcpy(c->h, init, sizeof init);
    c->total = 0;
    c->used = 0;
}


void
pvc_hash_add(PvcHash *c, const void *data, size_t n)
{
    const uint8_t *p = data;

    c->total += n;

    while (n > 0) {
        size_t room = sizeof c->buf - c->used;
        size_t take = n < room ? n : room;

        memcpy(c->buf + c->used, p, take);
        c->used += take;
        p += take;
        n -= take;

        if (c->used == sizeof c->buf) {
            sha_block(c, c->buf);
            c->used = 0;
        }
    }
}


void
pvc_hash_hex(PvcHash *c, char out[PVC_HEX])
{
    static const char digits[] = "0123456789abcdef";
    uint64_t bits = c->total * 8;
    uint8_t pad[72];
    size_t padn = (c->used < 56 ? 56 : 120) - c->used;

    memset(pad, 0, sizeof pad);
    pad[0] = 0x80;

    for (int i = 0; i < 8; i++) {
        pad[padn + usz(i)] = u8(iun((unsigned)(bits >> (56 - 8 * i)) & 0xFF));
    }

    pvc_hash_add(c, pad, padn + 8);

    for (int i = 0; i < 8; i++) {
        for (int j = 0; j < 4; j++) {
            uint32_t v = (c->h[i] >> (24 - 8 * j)) & 0xFF;

            out[i * 8 + j * 2] = digits[v >> 4];
            out[i * 8 + j * 2 + 1] = digits[v & 15];
        }
    }

    out[64] = '\0';
}


/* ------------------------------------------------------------ fingerprint */
/* A tagged, length-prefixed text: no two inputs can run together. */
static void
add_text(PvcHash *h, const char *tag, const char *text)
{
    uint64_t n = text != NULL ? strlen(text) : 0;

    pvc_hash_add(h, tag, strlen(tag) + 1);
    pvc_hash_add(h, &n, sizeof n);

    if (text != NULL) {
        pvc_hash_add(h, text, n);
    }
}


static void
add_bytes(PvcHash *h, const char *tag, const void *data, size_t len)
{
    uint64_t n = len;

    pvc_hash_add(h, tag, strlen(tag) + 1);
    pvc_hash_add(h, &n, sizeof n);
    pvc_hash_add(h, data, len);
}


static void
add_num(PvcHash *h, const char *tag, long v)
{
    char text[40];

    snprintf(text, sizeof text, "%ld", v);
    add_text(h, tag, text);
}


/*
 * The identity of a file: its path, its size and its time of change, and
 * its contents when it is not larger than limit.  A file that is not there
 * is a fact too.
 */
static void
add_file(PvcHash *h, const char *tag, const char *path, long limit)
{
    struct stat st;

    add_text(h, tag, path);

    if (path == NULL || stat(path, &st) != 0) {
        add_text(h, "missing", "");

        return;
    }

    add_num(h, "size", (long)st.st_size);
    add_num(h, "mtime", (long)st.st_mtim.tv_sec);
    add_num(h, "mtime-ns", (long)st.st_mtim.tv_nsec);

    if (st.st_size <= limit) {
        FILE *f = fopen(path, "rb");
        uint8_t buf[8192];
        size_t n;
        PvcHash inner;
        char hex[PVC_HEX];

        if (f == NULL) {
            add_text(h, "unreadable", "");

            return;
        }

        pvc_hash_init(&inner);

        while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
            pvc_hash_add(&inner, buf, n);
        }

        fclose(f);
        pvc_hash_hex(&inner, hex);
        add_text(h, "content", hex);
    }
}


/* The markers that go into the pages from outside the text. */
typedef struct {
    PvcHash *h;
    const PvcInput *in;
    int date; /* A marker that prints today. */
    int time; /* A marker that prints the time of day. */
    int file_times; /* A marker that prints the time of the file. */
} Walk;


static void
walk_doc(Walk *w, const Doc *d, const char *dir, int depth);


static void
walk_include(Walk *w, const Tok *k, const char *dir, int depth)
{
    MPayload p;
    char name[PATH_MAX];
    char path[PATH_MAX];
    const char *raw;
    Doc *sub;
    char err[160];
    char *slash;

    mp_parse(&p, marker_info(INCLUDE_MTYPE), tok_mdata(k), tok_mlen(k));
    raw = mp_get(&p, "1");
    str_copy(name, sizeof name, raw != NULL ? raw : "");
    mp_free(&p);

    for (char *c = name; *c != '\0'; c++) {
        if (*c == '\\') {
            *c = '/';
        }
    }

    for (int l = slen(name); l > 0 && name[l - 1] == ' '; l--) {
        name[l - 1] = '\0';
    }

    path[0] = '\0';

    if (name[0] == '/') {
        str_copy(path, sizeof path, name);
    } else if (dir != NULL && dir[0] != '\0') {
        path_join(path, sizeof path, dir, name);

        if (access(path, F_OK) != 0) {
            str_copy(path, sizeof path, name);
        }
    } else {
        str_copy(path, sizeof path, name);
    }

    add_file(w->h, "include", path, INCLUDE_LIMIT);

    if (depth + 1 > INCLUDE_DEPTH_MAX || access(path, R_OK) != 0) {
        return;
    }

    sub = doc_load(path, err, sizeof err);

    if (sub == NULL) {
        return;
    }

    slash = strrchr(path, '/');

    if (slash != NULL) {
        *slash = '\0';
    }

    walk_doc(w, sub, slash != NULL ? path : ".", depth + 1);
    doc_free(sub);
}


static void
walk_picture(Walk *w, const Tok *k)
{
    MPayload p;
    const char *name;
    char real[PATH_MAX];

    mp_parse(&p, marker_info(25), tok_mdata(k), tok_mlen(k));
    name = mp_get(&p, "1");

    if (name == NULL || name[0] == '\0') {
        add_text(w->h, "picture-noname", "");
    } else if (latex_find_picture(w->in->docdir, w->in->workdir, name, real,
                                  sizeof real, NULL, 0) != 0) {
        add_file(w->h, "picture", real, CONTENT_LIMIT);
    } else {
        add_text(w->h, "picture-missing", name);
    }

    mp_free(&p);
}


static void
walk_doc(Walk *w, const Doc *d, const char *dir, int depth)
{
    for (int i = 0; i < d->nitems; i++) {
        const Block *b = d->items[i].blk;

        if (d->items[i].type != IT_BLOCK || b == NULL) {
            continue;
        }

        for (int c = 0; c < b->ncols; c++) {
            const Text *t = &b->cols[c].text;

            for (int j = 0; j < t->n; j++) {
                const Tok *k = &t->v[j];

                if (k->kind != TK_MARKER) {
                    continue;
                }

                switch (tok_mtype(k)) {
                    case INCLUDE_MTYPE:
                        walk_include(w, k, dir, depth);
                        break;

                    case 25:
                        walk_picture(w, k);
                        break;

                    case 7:
                        w->date = 1;
                        break;

                    case 30:
                        w->date = 1;
                        w->time = 1;
                        break;

                    case 12:
                    case 14:
                        w->file_times = 1;
                        w->time = w->time != 0 || tok_mtype(k) == 14;
                        w->date = 1;
                        break;

                    default:
                        break;
                }
            }
        }
    }
}


/* The environment that LaTeX and the Printer read, and the settings files. */
static const char *const env_names[] = {
    "TEXINPUTS", "TEXFONTS", "TFMFONTS", "TEXMF", "TEXMFHOME", "TEXMFLOCAL",
    "TEXMFVAR", "TEXMFCNF", "TEXMFDIST", "TEXMFSYSVAR", "SOURCE_DATE_EPOCH",
    "FORCE_SOURCE_DATE", "TZ", "STRATA_PVCACHE_VERSION", "STRATA_PROGRAM_DIRS"};


void
pvc_fingerprint(const PvcInput *in, char out[PVC_HEX])
{
    PvcHash h;
    Walk w;
    Config cfg;
    char dir[PATH_MAX];
    char path[PATH_MAX];
    char latex[PATH_MAX];
    time_t now = marker_now();
    struct tm tmv;
    char when[48];

    pvc_hash_init(&h);
    w.h = &h;
    w.in = in;
    w.date = 0;
    w.time = 0;
    w.file_times = 0;

    /* (a) What is written for the Printer. */
    add_bytes(&h, "part", in->bytes, in->len);

    /* (b) The kind of part and the fields of the panel. */
    add_text(&h, "key", in->key);

    /* (c) The options and the settings that change the pages. */
    add_text(&h, "docdir", in->docdir);
    add_text(&h, "workdir", in->workdir);
    add_text(&h, "srcpath", in->srcpath);
    add_num(&h, "error-log", in->error_log);
    add_num(&h, "banner", in->banner);

    for (int i = 0; i < in->nextra; i++) {
        add_text(&h, "var", in->extra[i]);
    }

    for (size_t i = 0; i < sizeof env_names / sizeof env_names[0]; i++) {
        add_text(&h, env_names[i], getenv(env_names[i]));
    }

    config_load(&cfg);
    add_num(&h, "latex-markers-off", cfg.latex_markers_off);

    if (config_directory(dir, sizeof dir) == 0) {
        path_join(path, sizeof path, dir, "hyphenation");
        add_file(&h, "hyphenation", path, INCLUDE_LIMIT);
        path_join(path, sizeof path, dir, "fonts");
        add_file(&h, "fonts", path, INCLUDE_LIMIT);
    }

    /* (d) The files that the markers name. */
    {
        char docd[PATH_MAX];

        str_copy(docd, sizeof docd, in->docdir != NULL ? in->docdir : ".");
        walk_doc(&w, in->part, docd, 0);
    }

    /* The markers that print today, the time or the time of the file. */
    tmv = marker_tm(now);

    if (w.date != 0) {
        strftime(when, sizeof when, w.time != 0 ? "%Y-%m-%d %H:%M" :
                                                  "%Y-%m-%d", &tmv);
        add_text(&h, "today", when);
    }

    if (w.file_times != 0 && in->docpath != NULL) {
        add_file(&h, "document", in->docpath, 0);
    }

    /* (e) The version and the programs that make the pages. */
    add_text(&h, "version", strata_version);
    add_file(&h, "strprint", in->strprint, 0);

    if (sp_find("latex", latex, sizeof latex, NULL) == 0) {
        add_file(&h, "latex", latex, 0);
    } else {
        add_text(&h, "latex", "not found");
    }

    pvc_hash_hex(&h, out);
}


/* ------------------------------------------------------------------ cache */
int
pvc_enabled(void)
{
    const char *v = getenv("STRATA_NO_PREVIEW_CACHE");

    return v == NULL || strcmp(v, "1") != 0;
}


static int
env_number(const char *name, long dflt, long lo, long hi)
{
    const char *v = getenv(name);
    char *end;
    long n;

    if (v == NULL || v[0] == '\0') {
        return isz(lsz(dflt));
    }

    n = strtol(v, &end, 10);

    if (*end != '\0' || n < lo || n > hi) {
        return isz(lsz(dflt));
    }

    return isz(lsz(n));
}


int
pvc_max_entries(void)
{
    return env_number("STRATA_PVCACHE_MAX_ENTRIES", PVC_MAX_ENTRIES, 1, 1000);
}


long
pvc_max_bytes(void)
{
    const char *v = getenv("STRATA_PVCACHE_MAX_BYTES");
    char *end;
    long n;

    if (v == NULL || v[0] == '\0') {
        return PVC_MAX_BYTES;
    }

    n = strtol(v, &end, 10);

    return *end != '\0' || n < 1 ? PVC_MAX_BYTES : n;
}


/* Makes a directory that only the user can use, and the ones above it. */
static int
mkdir_private(const char *path)
{
    char up[PATH_MAX];
    char *slash;

    if (mkdir(path, 0700) == 0 || errno == EEXIST) {
        return 0;
    }

    if (errno != ENOENT) {
        return -1;
    }

    str_copy(up, sizeof up, path);
    slash = strrchr(up, '/');

    if (slash == NULL || slash == up) {
        return -1;
    }

    *slash = '\0';

    if (mkdir_private(up) != 0) {
        return -1;
    }

    return mkdir(path, 0700) == 0 || errno == EEXIST ? 0 : -1;
}


static int
cache_dir(char *out, size_t cap)
{
    char base[PATH_MAX];

    if (config_directory(base, sizeof base) != 0) {
        return -1;
    }

    path_join(out, cap, base, "preview-cache");

    return 0;
}


int
pvc_entry_dir(const char *docpath, char *out, size_t cap)
{
    char cache[PATH_MAX];
    char hex[PVC_HEX];
    char name[ENTRY_NAME + 1];
    PvcHash h;

    if (cache_dir(cache, sizeof cache) != 0) {
        return -1;
    }

    pvc_hash_init(&h);
    add_text(&h, "path", docpath != NULL ? docpath : "(no name)");
    pvc_hash_hex(&h, hex);
    memcpy(name, hex, ENTRY_NAME);
    name[ENTRY_NAME] = '\0';
    path_join(out, cap, cache, name);

    return 0;
}


/* Removes the files of an entry (a flat directory), then the directory. */
static void
rm_entry(const char *dir)
{
    DIR *dp = opendir(dir);
    struct dirent *de;

    if (dp != NULL) {
        while ((de = readdir(dp)) != NULL) {
            char p[PATH_MAX];

            if (strcmp(de->d_name, ".") == 0 || strcmp(de->d_name, "..") == 0) {
                continue;
            }

            path_join(p, sizeof p, dir, de->d_name);
            unlink(p);
        }

        closedir(dp);
    }

    rmdir(dir);
}


/* The size of the regular files of a flat directory. */
static long
entry_bytes(const char *dir)
{
    DIR *dp = opendir(dir);
    struct dirent *de;
    long total = 0;

    if (dp == NULL) {
        return 0;
    }

    while ((de = readdir(dp)) != NULL) {
        char p[PATH_MAX];
        struct stat st;

        path_join(p, sizeof p, dir, de->d_name);

        if (stat(p, &st) == 0 && S_ISREG(st.st_mode)) {
            total += (long)st.st_size;
        }
    }

    closedir(dp);

    return total;
}


typedef struct {
    char name[ENTRY_NAME + 8];
    struct timespec used;
    long bytes;
    int gone;
} Entry;


static int
older(const Entry *a, const Entry *b)
{
    if (a->used.tv_sec != b->used.tv_sec) {
        return a->used.tv_sec < b->used.tv_sec;
    }

    return a->used.tv_nsec < b->used.tv_nsec;
}


int
pvc_trim(const char *cachedir, int max_entries, long max_bytes, int max_days,
         const char *keep)
{
    DIR *dp = opendir(cachedir);
    struct dirent *de;
    Entry *v = NULL;
    int n = 0;
    int cap = 0;
    int dropped = 0;
    time_t now = time(NULL);

    if (dp == NULL) {
        return 0;
    }

    while ((de = readdir(dp)) != NULL) {
        char p[PATH_MAX];
        struct stat st;

        if (strcmp(de->d_name, ".") == 0 || strcmp(de->d_name, "..") == 0) {
            continue;
        }

        path_join(p, sizeof p, cachedir, de->d_name);

        if (stat(p, &st) != 0 || !S_ISDIR(st.st_mode)) {
            continue;
        }

        /* What an earlier run left half made is dropped at once. */
        if (de->d_name[0] == '.') {
            rm_entry(p);

            continue;
        }

        if (n == cap) {
            cap = cap > 0 ? cap * 2 : 32;
            v = realloc(v, usz(cap) * sizeof *v);

            if (v == NULL) {
                abort();
            }
        }

        str_copy(v[n].name, sizeof v[n].name, de->d_name);
        v[n].used = st.st_mtim;
        v[n].bytes = entry_bytes(p);
        v[n].gone = 0;
        n++;
    }

    closedir(dp);

    /* Too old, when a limit of days is set. */
    for (int i = 0; max_days > 0 && i < n; i++) {
        if (keep != NULL && strcmp(v[i].name, keep) == 0) {
            continue;
        }

        if (now - v[i].used.tv_sec > (time_t)max_days * 86400) {
            v[i].gone = 1;
        }
    }

    /* Then the oldest first, until the number and the size are right. */
    for (;;) {
        int pick = -1;
        long sum = 0;
        int count = 0;

        for (int i = 0; i < n; i++) {
            if (v[i].gone != 0) {
                continue;
            }

            count++;
            sum += v[i].bytes;

            if (keep != NULL && strcmp(v[i].name, keep) == 0) {
                continue;
            }

            if (pick < 0 || older(&v[i], &v[pick]) != 0) {
                pick = i;
            }
        }

        if (pick < 0 || (count <= max_entries && sum <= max_bytes)) {
            break;
        }

        v[pick].gone = 1;
    }

    for (int i = 0; i < n; i++) {
        if (v[i].gone != 0) {
            char p[PATH_MAX];

            path_join(p, sizeof p, cachedir, v[i].name);
            rm_entry(p);
            dropped++;
        }
    }

    free(v);

    return dropped;
}


/* Reads a small text file whole; NULL when it cannot be read. */
static char *
read_small(const char *path)
{
    FILE *f = fopen(path, "rb");
    char *buf;
    size_t n;

    if (f == NULL) {
        return NULL;
    }

    buf = malloc(65536);

    if (buf == NULL) {
        abort();
    }

    n = fread(buf, 1, 65535, f);
    fclose(f);
    buf[n] = '\0';

    return buf;
}


int
pvc_lookup(const char *docpath, const char *fp, char *dir, size_t cap)
{
    char file[PATH_MAX];
    char *text;
    char *line;
    char *save = NULL;
    int ok = 0;
    int head = 0;
    int same = 0;
    int clean = 0;
    int ended = 0;
    int have_dvi = 0;

    if (pvc_entry_dir(docpath, dir, cap) != 0) {
        return 0;
    }

    path_join(file, sizeof file, dir, ENTRY_FILE);
    text = read_small(file);

    if (text == NULL) {
        return 0;
    }

    ok = 1;

    for (line = strtok_r(text, "\n", &save); line != NULL && ok != 0;
         line = strtok_r(NULL, "\n", &save)) {
        if (strcmp(line, ENTRY_HEAD) == 0) {
            head = 1;
        } else if (strncmp(line, "fingerprint ", 12) == 0) {
            same = strcmp(line + 12, fp) == 0;
        } else if (strcmp(line, "status 0") == 0) {
            clean++;
        } else if (strcmp(line, "faults 0") == 0) {
            clean++;
        } else if (strncmp(line, "file ", 5) == 0) {
            long size = 0;
            char name[256];
            char path[PATH_MAX];
            struct stat st;

            if (sscanf(line + 5, "%ld %255s", &size, name) != 2 ||
                strchr(name, '/') != NULL) {
                ok = 0;
            } else {
                path_join(path, sizeof path, dir, name);

                if (stat(path, &st) != 0 || (long)st.st_size != size) {
                    ok = 0;
                }

                if (strcmp(name, "preview.dvi") == 0) {
                    have_dvi = 1;
                }
            }
        } else if (strcmp(line, "end") == 0) {
            ended = 1;
        } else {
            ok = 0;
        }
    }

    free(text);

    if (ok == 0 || head == 0 || same == 0 || clean != 2 || ended == 0 ||
        have_dvi == 0) {
        return 0;
    }

    utimes(dir, NULL);

    return 1;
}


/* Copies a file into the directory dir with mode 0600; returns its size. */
static long
copy_in(const char *from, const char *dir, const char *name)
{
    char to[PATH_MAX];
    FILE *in = fopen(from, "rb");
    FILE *out;
    uint8_t buf[16384];
    size_t n;
    long total = 0;
    int ok = 1;

    if (in == NULL) {
        return -1;
    }

    path_join(to, sizeof to, dir, name);
    out = fopen(to, "wb");

    if (out == NULL) {
        fclose(in);

        return -1;
    }

    chmod(to, 0600);

    while ((n = fread(buf, 1, sizeof buf, in)) > 0) {
        if (fwrite(buf, 1, n, out) != n) {
            ok = 0;
            break;
        }

        total += (long)n;
    }

    fclose(in);

    if (fclose(out) != 0) {
        ok = 0;
    }

    return ok != 0 ? total : -1;
}


void
pvc_store(const char *docpath, const char *fp, const char *workdir,
          const char *dvi, const char *const *skip, int nskip, int faults)
{
    char entry[PATH_MAX];
    char cache[PATH_MAX];
    char tmpl[PATH_MAX];
    char list[65536];
    char *tmp;
    DIR *dp;
    struct dirent *de;
    int len = 0;
    long total = 0;
    int have_dvi = 0;
    const char *slash;
    char keep[ENTRY_NAME + 1];
    char fpath[PATH_MAX];
    FILE *f;

    if (faults != 0 || pvc_entry_dir(docpath, entry, sizeof entry) != 0 ||
        cache_dir(cache, sizeof cache) != 0) {
        return;
    }

    if (mkdir_private(cache) != 0) {
        log_warn("stred: the preview cache folder %s cannot be made: %s; "
                 "the preview goes on without it", cache, strerror(errno));

        return;
    }

    path_join(tmpl, sizeof tmpl, cache, ".new.XXXXXX");
    tmp = mkdtemp(tmpl);

    if (tmp == NULL) {
        log_warn("stred: the preview cache entry cannot be made in %s: %s; "
                 "the preview goes on without it", cache, strerror(errno));

        return;
    }

    chmod(tmp, 0700);
    dp = opendir(workdir);

    if (dp == NULL) {
        rm_entry(tmp);

        return;
    }

    list[0] = '\0';

    while ((de = readdir(dp)) != NULL) {
        char from[PATH_MAX];
        struct stat st;
        int skipped = 0;
        long got;

        path_join(from, sizeof from, workdir, de->d_name);

        if (stat(from, &st) != 0 || !S_ISREG(st.st_mode)) {
            continue;
        }

        for (int i = 0; i < nskip; i++) {
            skipped |= strcmp(de->d_name, skip[i]) == 0;
        }

        if (skipped != 0 || strchr(de->d_name, ' ') != NULL ||
            strcmp(de->d_name, ENTRY_FILE) == 0) {
            continue;
        }

        got = copy_in(from, tmp, de->d_name);

        if (got < 0) {
            closedir(dp);
            rm_entry(tmp);
            log_warn("stred: the file %s cannot be kept in the preview "
                     "cache: %s; the preview goes on without it", from,
                     strerror(errno));

            return;
        }

        total += got;

        if (strcmp(de->d_name, dvi) == 0) {
            have_dvi = 1;
        }

        if (len < (int)sizeof list - 300) {
            len += snprintf(list + len, sizeof list - usz(len),
                            "file %ld %s\n", got, de->d_name);
        }
    }

    closedir(dp);

    if (have_dvi == 0 || total > pvc_max_bytes()) {
        rm_entry(tmp);

        return;
    }

    /* The file DVI keeps one name in the entry. */
    if (strcmp(dvi, "preview.dvi") != 0) {
        rm_entry(tmp);

        return;
    }

    path_join(fpath, sizeof fpath, tmp, ENTRY_FILE);
    f = fopen(fpath, "wb");

    if (f == NULL) {
        rm_entry(tmp);

        return;
    }

    chmod(fpath, 0600);
    fprintf(f, "%s\nfingerprint %s\nstatus 0\nfaults 0\n%send\n", ENTRY_HEAD,
            fp, list);

    if (fclose(f) != 0) {
        rm_entry(tmp);

        return;
    }

    rm_entry(entry);

    if (rename(tmp, entry) != 0) {
        log_warn("stred: the preview cache entry %s cannot be put in place: "
                 "%s; the preview goes on without it", entry,
                 strerror(errno));
        rm_entry(tmp);

        return;
    }

    slash = strrchr(entry, '/');
    str_copy(keep, sizeof keep, slash != NULL ? slash + 1 : entry);
    pvc_trim(cache, pvc_max_entries(), pvc_max_bytes(), PVC_MAX_AGE_DAYS,
             keep);
}
