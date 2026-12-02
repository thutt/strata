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

/* wwbmark.c - the findings of the Writing Aids as markers in the text. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "marker.h"
#include "util.h"
#include "wwbmark.h"

/* The records of a finding marker, besides the author and the time. */
#define REC_KIND "3"
#define REC_RULE "4"
#define REC_MEASURE "5"
#define REC_ADVICE "6"

/* The records of a Comment marker that name the author and the time. */
#define REC_AUTHOR "1"
#define REC_TIME "2"

/* The start of the value of the record 3 of every finding marker. */
#define KIND_PREFIX "wwb-"


typedef struct {
    const char *id;
    const char *rule;
    const char *advice;
    const char *label;
} KindInfo;

static const KindInfo kinds[WWB_K_COUNT] = {
    {"long-sentence", "Long sentence",
     "Cut it into two sentences, or take out the words that add nothing.",
     "Long sentence"},
    {"expletive-opening", "Sentence that opens with there is or it is",
     "Start with the subject: say who or what does the action.",
     "Expletive opening"},
    {"passive-voice", "Passive voice (an estimate)",
     "Name the one who acts, and use an active verb.", "Passive voice"},
    {"doubled-word", "Doubled word", "Take out one of the two words.",
     "Doubled word"},
    {"wordy-phrase", "Wordy or misused phrase",
     "Use the shorter or the right form that is named.", "Wordy phrase"}};


int
wwbm_is(const Tok *k)
{
    return marker_is_finding(k);
}


/*
 * The index in the table of kinds of a finding marker, or -1 when the token
 * is no finding or its kind is not known.
 */
static int
kind_index(const Tok *k)
{
    MPayload p;
    const char *v;
    int found = -1;

    if (wwbm_is(k) == 0) {
        return -1;
    }

    mp_parse(&p, marker_info(6), tok_mdata(k), tok_mlen(k));
    v = mp_get(&p, REC_KIND);

    if (v != NULL && strncmp(v, KIND_PREFIX, strlen(KIND_PREFIX)) == 0) {
        for (int i = 0; i < WWB_K_COUNT; i++) {
            if (strcmp(v + strlen(KIND_PREFIX), kinds[i].id) == 0) {
                found = i;
                break;
            }
        }
    }

    mp_free(&p);

    return found;
}


static void
copy_rec(const MPayload *p, const char *id, char *out, size_t cap)
{
    const char *v = mp_get(p, id);

    str_copy(out, cap, v != NULL ? v : "");
}


void
wwbm_parts(const Tok *k, char *rule, size_t rcap, char *measure, size_t mcap,
           char *advice, size_t acap)
{
    MPayload p;

    rule[0] = '\0';
    measure[0] = '\0';
    advice[0] = '\0';

    if (k->kind != TK_MARKER || tok_mtype(k) != 6) {
        return;
    }

    mp_parse(&p, marker_info(6), tok_mdata(k), tok_mlen(k));
    copy_rec(&p, REC_RULE, rule, rcap);
    copy_rec(&p, REC_MEASURE, measure, mcap);
    copy_rec(&p, REC_ADVICE, advice, acap);
    mp_free(&p);
}


/* A text that can go into a record: no control byte, no line end. */
static void
clean(char *s)
{
    for (; *s != '\0'; s++) {
        if (u8(*s) < 0x20 || u8(*s) == 0x7F) {
            *s = ' ';
        }
    }
}


/* The parts of a finding: the rule, the measure and the advice. */
static void
finding_parts(const WwbFinding *f, int long_words, char *rule, size_t rcap,
              char *measure, size_t mcap, char *advice, size_t acap)
{
    const KindInfo *ki = &kinds[f->kind];
    const char *arrow;

    str_copy(rule, rcap, ki->rule);
    str_copy(advice, acap, ki->advice);

    if (f->kind == WWB_K_LONG) {
        const char *colon = strstr(f->text, ": ");

        snprintf(measure, mcap, "%d words, more than the limit of %d: %s",
                 f->words, long_words, colon != NULL ? colon + 2 : f->text);
    } else if (f->kind == WWB_K_PHRASE &&
               (arrow = strstr(f->text, " -> ")) != NULL) {
        size_t n = lsz(arrow - f->text);

        n = n < mcap - 1 ? n : mcap - 1;
        memcpy(measure, f->text, n);
        measure[n] = '\0';
        str_copy(advice, acap, arrow + 4);
    } else {
        str_copy(measure, mcap, f->text);
    }

    clean(rule);
    clean(measure);
    clean(advice);
}


/* The marker of a finding, as the bytes of its payload. */
static uint8_t *
marker_bytes(const WwbFinding *f, int long_words, const char *when,
             size_t *len)
{
    MPayload p;
    char rule[160];
    char measure[700];
    char advice[400];
    char kind[64];
    char line[1400];
    uint8_t *bytes;

    finding_parts(f, long_words, rule, sizeof rule, measure, sizeof measure,
                  advice, sizeof advice);
    snprintf(kind, sizeof kind, KIND_PREFIX "%s", kinds[f->kind].id);
    snprintf(line, sizeof line, "%s. %s. %s", rule, measure, advice);
    clean(line);
    mp_parse(&p, marker_info(6), NULL, 0);
    mp_set_nested_plain(&p, line);
    mp_set(&p, REC_AUTHOR, WWBM_AUTHOR, 1);
    mp_set(&p, REC_TIME, when, 1);
    mp_set(&p, REC_KIND, kind, 1);
    mp_set(&p, REC_RULE, rule, 1);
    mp_set(&p, REC_MEASURE, measure, 1);
    mp_set(&p, REC_ADVICE, advice, 1);
    bytes = mp_build(&p, len);
    mp_free(&p);

    return bytes;
}


/* The document changed: its blocks are laid out again. */
static void
changed(Editor *e)
{
    for (int i = 0; i < e->doc->nitems; i++) {
        if (is_edit_block(e->doc, i) != 0) {
            e->doc->items[i].blk->dirty = 1;
        }
    }

    doc_touch(e->doc);
    ed_invalidate(e);
    ed_fix_cursor(e);
}


/*
 * Removes the finding markers (those of the kind with this index in the
 * table of kinds, or every one when kind is -1); the cursor moves back over
 * what goes.
 */
static int
remove_markers(Editor *e, int kind)
{
    Doc *d = e->doc;
    int removed = 0;

    for (int i = 0; i < d->nitems; i++) {
        if (is_edit_block(d, i) == 0) {
            continue;
        }

        for (int c = 0; c < d->items[i].blk->ncols; c++) {
            Text *t = &d->items[i].blk->cols[c].text;

            for (int k = t->n - 1; k >= 0; k--) {
                if (wwbm_is(&t->v[k]) == 0) {
                    continue;
                }

                if (kind >= 0 && kind_index(&t->v[k]) != kind) {
                    continue;
                }

                text_delete(t, k, 1);
                removed++;

                if (e->cur.item == i && e->cur.col == c && e->cur.tok > k) {
                    e->cur.tok--;
                }
            }
        }
    }

    return removed;
}


int
wwbm_count(const Doc *d)
{
    int n = 0;

    for (int i = 0; i < d->nitems; i++) {
        if (d->items[i].type != IT_BLOCK || d->items[i].blk == NULL) {
            continue;
        }

        for (int c = 0; c < d->items[i].blk->ncols; c++) {
            const Text *t = &d->items[i].blk->cols[c].text;

            for (int k = 0; k < t->n; k++) {
                n += wwbm_is(&t->v[k]);
            }
        }
    }

    return n;
}


int
wwbm_remove_all(Editor *e)
{
    int n = remove_markers(e, -1);

    if (n > 0) {
        changed(e);
    }

    return n;
}


int
wwbm_kind_counts(const Doc *d, WwbmKind *out, int cap)
{
    int count[WWB_K_COUNT] = {0};
    int n = 0;

    for (int i = 0; i < d->nitems; i++) {
        if (d->items[i].type != IT_BLOCK || d->items[i].blk == NULL) {
            continue;
        }

        for (int c = 0; c < d->items[i].blk->ncols; c++) {
            const Text *t = &d->items[i].blk->cols[c].text;

            for (int k = 0; k < t->n; k++) {
                int q = kind_index(&t->v[k]);

                if (q >= 0) {
                    count[q]++;
                }
            }
        }
    }

    for (int q = 0; q < WWB_K_COUNT && n < cap; q++) {
        if (count[q] > 0) {
            out[n].id = kinds[q].id;
            out[n].label = kinds[q].label;
            out[n].count = count[q];
            n++;
        }
    }

    return n;
}


int
wwbm_remove_kind(Editor *e, const char *id)
{
    int n;

    for (int q = 0; q < WWB_K_COUNT; q++) {
        if (strcmp(kinds[q].id, id) != 0) {
            continue;
        }

        n = remove_markers(e, q);

        if (n > 0) {
            changed(e);
        }

        return n;
    }

    return 0;
}


int
wwbm_remove_here(Editor *e)
{
    Text *t = ed_text(e);

    if (t == NULL || e->cur.tok < 0 || e->cur.tok >= t->n ||
        wwbm_is(&t->v[e->cur.tok]) == 0) {
        return 0;
    }

    text_delete(t, e->cur.tok, 1);
    changed(e);

    return 1;
}


/* A place for a marker: the finding, and where its last character is. */
typedef struct {
    const WwbFinding *f;
    int seq;
    int item;
    int col;
    int tok;
} Spot;


static int
spot_by_end(const void *a, const void *b)
{
    const Spot *x = a;
    const Spot *y = b;

    if (x->f->end != y->f->end) {
        return x->f->end < y->f->end ? -1 : 1;
    }

    return x->seq - y->seq;
}


/* The last place first; for one place the finding that came first first. */
static int
spot_by_place(const void *a, const void *b)
{
    const Spot *x = a;
    const Spot *y = b;

    if (x->item != y->item) {
        return y->item - x->item;
    }

    if (x->col != y->col) {
        return y->col - x->col;
    }

    if (x->tok != y->tok) {
        return y->tok - x->tok;
    }

    return y->seq - x->seq;
}


/*
 * Finds the character of each spot (the spots are in order of the number of
 * the character): the characters of the document are counted as the report
 * counts them, one for each character token.  Returns how many were found.
 */
static int
place_spots(const Doc *d, Spot *v, int n)
{
    long cnt = 0;
    int j = 0;

    for (int i = 0; i < d->nitems && j < n; i++) {
        const Item *it = &d->items[i];

        if (it->type != IT_BLOCK || it->blk == NULL) {
            continue;
        }

        for (int c = 0; c < it->blk->ncols && j < n; c++) {
            const Text *t = &it->blk->cols[c].text;

            for (int k = 0; k < t->n && j < n; k++) {
                if (t->v[k].kind != TK_CHAR) {
                    continue;
                }

                cnt++;

                while (j < n && v[j].f->end < cnt) {
                    v[j].item = -1;
                    j++;
                }

                while (j < n && v[j].f->end == cnt) {
                    v[j].item = i;
                    v[j].col = c;
                    v[j].tok = k;
                    j++;
                }
            }
        }
    }

    for (; j < n; j++) {
        v[j].item = -1;
    }

    return j;
}


int
wwbm_apply(Editor *e, const WwbResult *r, int long_words, int *unmarked)
{
    const WwbList *lists[WWB_K_COUNT] = {&r->long_list, &r->expletive_list,
                                         &r->passive_list, &r->doubled_list,
                                         &r->phrase_list};
    const int totals[WWB_K_COUNT] = {r->long_sentences, r->expletives,
                                     r->passives, r->doubled, r->phrases};
    Doc *d = e->doc;
    int n = 0;
    int seq = 0;
    int inserted = 0;
    int removed;
    Spot *spots;
    char when[40];
    time_t now = time(NULL);
    struct tm tmv;

    *unmarked = 0;

    for (int k = 0; k < WWB_K_COUNT; k++) {
        n += lists[k]->n;
        *unmarked += totals[k] - lists[k]->n;
    }

    when[0] = '\0';

    if (localtime_r(&now, &tmv) != NULL) {
        strftime(when, sizeof when, "%Y-%m-%d %H:%M", &tmv);
    }

    /*
     * A new run replaces the markers of the last one, except the markers of a
     * rule that is off in Setup: only Clear findings of a kind removes those.
     */
    if (r->off == 0) {
        removed = remove_markers(e, -1);
    } else {
        removed = 0;

        for (int k = 0; k < WWB_K_COUNT; k++) {
            if ((r->off & WWB_KIND_BIT(k)) == 0) {
                removed += remove_markers(e, k);
            }
        }
    }

    spots = calloc(usz(n > 0 ? n : 1), sizeof *spots);

    for (int k = 0; k < WWB_K_COUNT; k++) {
        for (int i = 0; i < lists[k]->n; i++) {
            spots[seq].f = &lists[k]->v[i];
            spots[seq].seq = seq;
            seq++;
        }
    }

    qsort(spots, usz(n), sizeof *spots, spot_by_end);
    place_spots(d, spots, n);
    qsort(spots, usz(n), sizeof *spots, spot_by_place);

    for (int s = 0; s < n; s++) {
        Text *t;
        uint8_t *bytes;
        size_t blen;
        int at;

        if (spots[s].item < 0 || is_edit_block(d, spots[s].item) == 0) {
            *unmarked += 1;

            continue;
        }

        t = &d->items[spots[s].item].blk->cols[spots[s].col].text;
        at = spots[s].tok + 1;
        bytes = marker_bytes(spots[s].f, long_words, when, &blen);
        text_insert(t, at, tok_marker(6, bytes, blen));
        free(bytes);
        inserted++;

        if (e->cur.item == spots[s].item && e->cur.col == spots[s].col &&
            e->cur.tok >= at) {
            e->cur.tok++;
        }
    }

    if (inserted > 0 || removed > 0) {
        changed(e);
    }

    free(spots);

    return inserted;
}


/* The order of two places in the document. */
static int
place_cmp(const Pos *a, const Pos *b)
{
    if (a->item != b->item) {
        return a->item - b->item;
    }

    if (a->col != b->col) {
        return a->col - b->col;
    }

    return a->tok - b->tok;
}


int
wwbm_find_kind(const Doc *d, const Pos *from, int forward,
               int (*is)(const Tok *k), Pos *out, int *wrapped)
{
    int have = 0;
    Pos first = {0, 0, 0};
    Pos last = {0, 0, 0};
    Pos best = {0, 0, 0};
    int found = 0;

    *wrapped = 0;

    for (int i = 0; i < d->nitems; i++) {
        if (d->items[i].type != IT_BLOCK || d->items[i].blk == NULL) {
            continue;
        }

        for (int c = 0; c < d->items[i].blk->ncols; c++) {
            const Text *t = &d->items[i].blk->cols[c].text;

            for (int k = 0; k < t->n; k++) {
                Pos p = {i, c, k};

                if (is(&t->v[k]) == 0) {
                    continue;
                }

                if (have == 0) {
                    first = p;
                    have = 1;
                }

                last = p;

                if (forward != 0 && found == 0 && place_cmp(&p, from) > 0) {
                    best = p;
                    found = 1;
                }

                if (forward == 0 && place_cmp(&p, from) < 0) {
                    best = p;
                    found = 1;
                }
            }
        }
    }

    if (have == 0) {
        return 0;
    }

    if (found == 0) {
        best = forward != 0 ? first : last;
        *wrapped = 1;
    }

    *out = best;

    return 1;
}


int
wwbm_find_comment(Editor *e, int forward)
{
    Pos at;
    int wrapped;
    int number = 0;
    int total = 0;
    int finding;

    if (wwbm_find_kind(e->doc, &e->cur, forward, marker_is_comment, &at,
                       &wrapped) == 0) {
        ed_msg(e, "No comment in the document.");

        return 0;
    }

    for (int i = 0; i < e->doc->nitems; i++) {
        if (e->doc->items[i].type != IT_BLOCK || e->doc->items[i].blk == NULL) {
            continue;
        }

        for (int c = 0; c < e->doc->items[i].blk->ncols; c++) {
            const Text *t = &e->doc->items[i].blk->cols[c].text;

            for (int k = 0; k < t->n; k++) {
                Pos p = {i, c, k};

                if (marker_is_comment(&t->v[k]) == 0) {
                    continue;
                }

                total++;

                if (place_cmp(&p, &at) <= 0) {
                    number++;
                }
            }
        }
    }

    finding = marker_is_finding(
        &e->doc->items[at.item].blk->cols[at.col].text.v[at.tok]);
    ed_goto(e, at.item, at.col, at.tok);
    ed_msg(e, "%sComment %d of %d%s",
           wrapped == 0 ? "" :
           forward != 0 ? "Wrapped to the start.  " :
                          "Wrapped to the end.  ",
           number, total, finding != 0 ? " (Writing Aids finding)" : "");

    return 1;
}


int
wwbm_find(Editor *e, int forward)
{
    Pos at;
    int wrapped;
    int n = wwbm_count(e->doc);
    int number = 0;
    char rule[160];
    char measure[700];
    char advice[400];

    if (n == 0) {
        ed_msg(e, "No Writing Aids findings in the text");

        return 0;
    }

    wwbm_find_kind(e->doc, &e->cur, forward, wwbm_is, &at, &wrapped);

    /* The number of the marker among those of the document. */
    for (int i = 0; i < e->doc->nitems; i++) {
        if (e->doc->items[i].type != IT_BLOCK ||
            e->doc->items[i].blk == NULL) {
            continue;
        }

        for (int c = 0; c < e->doc->items[i].blk->ncols; c++) {
            const Text *t = &e->doc->items[i].blk->cols[c].text;

            for (int k = 0; k < t->n; k++) {
                Pos p = {i, c, k};

                if (wwbm_is(&t->v[k]) != 0 && place_cmp(&p, &at) <= 0) {
                    number++;
                }
            }
        }
    }

    ed_goto(e, at.item, at.col, at.tok);
    wwbm_parts(&e->doc->items[at.item].blk->cols[at.col].text.v[at.tok], rule,
               sizeof rule, measure, sizeof measure, advice, sizeof advice);
    ed_msg(e, "%sFinding %d of %d: %s",
           wrapped == 0 ? "" :
           forward != 0 ? "Wrapped to the start.  " :
                          "Wrapped to the end.  ",
           number, n, rule);

    return 1;
}


void
wwbm_pane_lines(const Tok *k, WwbLines *out)
{
    char rule[160];
    char measure[700];
    char advice[400];
    char line[1200];

    memset(out, 0, sizeof *out);
    wwbm_parts(k, rule, sizeof rule, measure, sizeof measure, advice,
               sizeof advice);
    wwb_lines_add(out, 1, rule[0] != '\0' ? rule : "Writing Aids finding");
    snprintf(line, sizeof line, "Rule: %s", rule);
    wwb_lines_add(out, 0, line);
    snprintf(line, sizeof line, "Measure: %s", measure);
    wwb_lines_add(out, 0, line);
    snprintf(line, sizeof line, "Advice: %s", advice);
    wwb_lines_add(out, 0, line);
    wwb_lines_add(out, 0, "Esc closes this pane.  Ctrl-W goes back to the "
                          "text.  The finding cannot be changed here.");
}
