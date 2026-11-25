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
 * pvcache.h - the pages of the last preview of a document, kept for the next
 * one.  A fingerprint (SHA-256) is made over everything that goes into the
 * pages of a preview; when the fingerprint of a new preview is the one of
 * the entry of the document, the Printer is not run again and the Viewer
 * shows the kept DVI file.  See docs/PREVIEW-VIEWER.txt.
 */
#ifndef PVCACHE_H
#define PVCACHE_H
#include "msdoc.h"
#include <stddef.h>
#include <stdint.h>

/* The longest number of documents and of bytes that the cache keeps. */
#define PVC_MAX_ENTRIES 20
#define PVC_MAX_BYTES (200L * 1024L * 1024L)

/*
 * The entries older than this many days are dropped when the cache is
 * trimmed; 0 means no limit (the fingerprint, not the clock, decides).
 */
#define PVC_MAX_AGE_DAYS 0

/* The size of a fingerprint as text, with the end of the string. */
#define PVC_HEX 65

/* A running SHA-256. */
typedef struct {
    uint32_t h[8];
    uint64_t total;
    uint8_t buf[64];
    size_t used;
} PvcHash;


void
pvc_hash_init(PvcHash *c);


void
pvc_hash_add(PvcHash *c, const void *data, size_t n);


/* Writes the 64 hexadecimal digits of the hash and the end of the string. */
void
pvc_hash_hex(PvcHash *c, char out[PVC_HEX]);


/* What goes into the fingerprint (the caller owns every pointer). */
typedef struct {
    const uint8_t *bytes; /* The part document as it is written. */
    size_t len;
    Doc *part; /* The part, to find the files that its markers name. */
    const char *docpath; /* The full path of the document, or NULL. */
    const char *docdir;
    const char *workdir;
    const char *srcpath;
    const char *key; /* Kind of part and the fields of the panel. */
    const char *strprint; /* The path of the Printer. */
    int error_log;
    int banner;
    const char *const *extra; /* The variables of the run, as arguments. */
    int nextra;
} PvcInput;


/* Makes the fingerprint of a preview. */
void
pvc_fingerprint(const PvcInput *in, char out[PVC_HEX]);


/* 1 when the cache is used (STRATA_NO_PREVIEW_CACHE is not 1). */
int
pvc_enabled(void);


/*
 * The directory of the entry of the document (the name is made from the
 * path) under preview-cache of the settings folder.  Returns 0 and the path,
 * or -1 when there is no settings folder.
 */
int
pvc_entry_dir(const char *docpath, char *out, size_t cap);


/*
 * 1 when the entry of the document is complete, has this fingerprint, holds
 * the DVI file and every file that the Viewer needs, and records a run of
 * the Printer that ended without errors and without warnings.  The time of
 * the last use of the entry is then set to now.  dir gets the entry.
 */
int
pvc_lookup(const char *docpath, const char *fp, char *dir, size_t cap);


/*
 * Keeps the files of workdir (all but the names in skip) as the entry of the
 * document, then trims the cache.  Nothing is stored when the run had
 * errors or print errors (faults), and nothing ever fails: a problem is a
 * note in the log.  dvi is the name of the DVI file in workdir.
 */
void
pvc_store(const char *docpath, const char *fp, const char *workdir,
          const char *dvi, const char *const *skip, int nskip, int faults);


/*
 * Drops the entries beyond max_entries (the oldest by the time of the last
 * use go first), then more until the cache is no larger than max_bytes, and
 * those older than max_days days when that is more than 0; keep names an
 * entry that stays whatever it is.  Returns how many entries were dropped.
 */
int
pvc_trim(const char *cachedir, int max_entries, long max_bytes, int max_days,
         const char *keep);


/* The bounds, as the environment of a test may set them. */
int
pvc_max_entries(void);


long
pvc_max_bytes(void);
#endif
