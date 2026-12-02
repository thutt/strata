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
 * wwbrep.c - the report of the Writing Aids: its lines, the document that
 * holds them, and the place that a line names.
 */
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "log.h"
#include "util.h"
#include "wwb.h"

static void *
xrealloc(void *p, size_t n)
{
    void *q = realloc(p, n != 0 ? n : 1);

    if (q == NULL) {
        log_fatal(1, "wwbrep: out of memory allocating %zu bytes", n);
    }

    return q;
}


void
wwb_lines_free(WwbLines *l)
{
    for (int i = 0; i < l->n; i++) {
        free(l->v[i].s);
    }

    free(l->v);
    memset(l, 0, sizeof *l);
}


static void
wl_add(WwbLines *l, int headline, const char *s)
{
    size_t n = strlen(s);

    if (l->n == l->cap) {
        l->cap = l->cap == 0 ? 64 : l->cap * 2;
        l->v = xrealloc(l->v, usz(l->cap) * sizeof *l->v);
    }

    l->v[l->n].headline = headline;
    l->v[l->n].s = xrealloc(NULL, n + 1);
    memcpy(l->v[l->n].s, s, n + 1);
    l->n++;
}


void
wwb_lines_add(WwbLines *l, int headline, const char *s)
{
    wl_add(l, headline, s);
}


static void
wl_addf(WwbLines *l, int headline, const char *fmt, ...)
    __attribute__((format(printf, 3, 4)));


static void
wl_addf(WwbLines *l, int headline, const char *fmt, ...)
{
    char buf[1400];
    va_list ap;

    va_start(ap, fmt);
    vsnprintf(buf, sizeof buf, fmt, ap);
    va_end(ap);
    wl_add(l, headline, buf);
}


/*
 * The lines of a list of findings: the first WWB_LIST_MAX of them, and the
 * count of those that are not listed.
 */
static void
wl_list(WwbLines *l, const WwbList *list, int total)
{
    int shown = list->n < WWB_LIST_MAX ? list->n : WWB_LIST_MAX;

    for (int i = 0; i < shown; i++) {
        const WwbFinding *f = &list->v[i];

        wl_addf(l, 0, "Pos %ld  Sect %s  %.1100s", f->pos, f->sect, f->text);
    }

    if (total > shown) {
        wl_addf(l, 0, "%d more are not listed.", total - shown);
    }
}


static double
percent(int part, int whole)
{
    return whole > 0 ? 100.0 * part / whole : 0.0;
}


#define OFF_TEXT "off (Setup, Writing Aids)"


/* 1 when the rule of the kind was turned off in Setup (W145). */
static int
rule_off(const WwbResult *r, int kind)
{
    return (r->off & WWB_KIND_BIT(kind)) != 0;
}


/* The count of a kind for a line of the summary: the number, or off. */
static const char *
count_text(const WwbResult *r, int kind, int n, char *buf, size_t cap)
{
    if (rule_off(r, kind) != 0) {
        return "off";
    }

    snprintf(buf, cap, "%d", n);

    return buf;
}


static void
rep_header(const WwbResult *r, const char *scope, const char *lang,
           WwbLines *l)
{
    wl_addf(l, 0, "Analysed: %s.", scope);

    if (lang != NULL && lang[0] != '\0' &&
        !(lang[0] == 'e' && lang[1] == 'n')) {
        wl_addf(l, 0, "Language: the dictionary language is %s.  The counts, "
                      "the grades and the lists are made for English text "
                      "only.", lang);
    } else {
        wl_add(l, 0, "Language: English.  The counts, the grades and the "
                     "lists are made for English text only.");
    }

    (void) r;
}


static void
rep_summary(const WwbResult *r, const char *scope, const char *lang,
            WwbLines *l)
{
    wl_add(l, 1, "Summary");
    rep_header(r, scope, lang, l);

    if (r->words == 0 || r->sentences == 0) {
        wl_add(l, 0, "There is no text to analyse.");

        return;
    }

    wl_addf(l, 0, "Paragraphs %d  Sentences %d  Words %d", r->paragraphs,
            r->sentences, r->words);
    wl_addf(l, 0, "Letters %d  Syllables %d (ESTIMATE: rules and a list of "
                  "exceptions)", r->letters, r->syllables);
    wl_addf(l, 0, "Average word length %.2f letters, %.2f syllables",
            (double) r->letters / r->words, (double) r->syllables / r->words);
    wl_addf(l, 0, "Average sentence length %.1f words",
            (double) r->words / r->sentences);
    wl_addf(l, 0, "Pos %ld  Sect %s  Longest sentence: %d word%s",
            r->longest_pos, r->longest_sect, r->longest,
            r->longest == 1 ? "" : "s");
    wl_addf(l, 0, "Pos %ld  Sect %s  Shortest sentence: %d word%s",
            r->shortest_pos, r->shortest_sect, r->shortest,
            r->shortest == 1 ? "" : "s");
    if (rule_off(r, WWB_K_LONG) != 0) {
        wl_addf(l, 0, "Short sentences (fewer than 14 words): %d  Long "
                      "sentences: " OFF_TEXT, r->short_sentences);
    } else {
        wl_addf(l, 0, "Short sentences (fewer than 14 words): %d  Long "
                      "sentences (more than %d words): %d",
                r->short_sentences, r->long_words, r->long_sentences);
    }

    wl_add(l, 0, "Readability grades (W words, N sentences, S syllables, L "
                 "letters):");
    wl_addf(l, 0, "Kincaid grade %.1f = 11.8*S/W + 0.39*W/N - 15.59",
            r->kincaid);
    wl_addf(l, 0, "Automated Readability Index %.1f = 4.71*L/W + 0.5*W/N - "
                  "21.43", r->ari);
    wl_addf(l, 0, "Coleman-Liau grade %.1f = 5.88*L/W - 29.5*N/W - 15.8",
            r->coleman);
    wl_addf(l, 0, "Flesch reading ease %.1f = 206.835 - 84.6*S/W - 1.015*W/N",
            r->flesch);
    wl_add(l, 0, "The grades are crude: they compare drafts of one kind of "
                 "text and do not judge a text.");
    wl_addf(l, 0, "Nominalizations (ESTIMATE): %d words end in tion, ment, "
                  "ness or ity, %.1f%% of the words", r->nominalizations,
            percent(r->nominalizations, r->words));
    if (rule_off(r, WWB_K_PASSIVE) != 0) {
        wl_add(l, 0, "Passive sentences: " OFF_TEXT);
    } else {
        wl_addf(l, 0, "Passive sentences (ESTIMATE): %d, %.1f%% of the "
                      "sentences", r->passives,
                percent(r->passives, r->sentences));
    }

    char ne[16];
    char nd[16];
    char np[16];

    wl_addf(l, 0, "Expletive openers: %s  Doubled words: %s  Phrases: %s",
            count_text(r, WWB_K_EXPLETIVE, r->expletives, ne, sizeof ne),
            count_text(r, WWB_K_DOUBLED, r->doubled, nd, sizeof nd),
            count_text(r, WWB_K_PHRASE, r->phrases, np, sizeof np));

    if (r->notes_on == 0) {
        wl_addf(l, 0, "Usage notes are off: %d found.  The line +notes in "
                      "strata.phrases lists them.", r->notes_found);
    }
}


static void
rep_phrases(const WwbResult *r, WwbLines *l)
{
    wl_add(l, 1, "Phrases");
    wl_add(l, 0, "Wordy and misused phrases of the built-in list (derived from "
                 "GNU diction) and of the file strata.phrases.  The advice "
                 "is a suggestion.  The line !phrase in strata.phrases "
                 "dismisses an entry.");

    if (rule_off(r, WWB_K_PHRASE) != 0) {
        wl_add(l, 0, "The rule of the phrases is " OFF_TEXT ".");

        return;
    }

    if (r->phrases == 0) {
        wl_add(l, 0, "No phrase of the list was found.");

        return;
    }

    wl_list(l, &r->phrase_list, r->phrases);
}


static void
rep_sentences(const WwbResult *r, WwbLines *l)
{
    wl_add(l, 1, "Sentences");

    if (rule_off(r, WWB_K_LONG) != 0) {
        wl_add(l, 0, "Long sentences: " OFF_TEXT);
    } else {
        wl_addf(l, 0, "Long sentences (more than %d words): %d",
                r->long_words, r->long_sentences);
        wl_list(l, &r->long_list, r->long_sentences);
    }

    if (rule_off(r, WWB_K_EXPLETIVE) != 0) {
        wl_add(l, 0, "Sentences that open with an expletive: " OFF_TEXT);
    } else {
        wl_addf(l, 0, "Sentences that open with an expletive (There is, It "
                      "is ... that): %d", r->expletives);
        wl_list(l, &r->expletive_list, r->expletives);
    }

    if (rule_off(r, WWB_K_PASSIVE) != 0) {
        wl_add(l, 0, "Sentences with a passive: " OFF_TEXT);
    } else {
        wl_addf(l, 0, "Sentences with a passive (ESTIMATE: a form of to be "
                      "and a participle; the form is in square brackets): "
                      "%d", r->passives);
        wl_list(l, &r->passive_list, r->passives);
    }
}


static void
rep_doubled(const WwbResult *r, WwbLines *l)
{
    wl_add(l, 1, "Doubled words");

    if (rule_off(r, WWB_K_DOUBLED) != 0) {
        wl_add(l, 0, "The rule of the doubled words is " OFF_TEXT ".");

        return;
    }

    if (r->doubled == 0) {
        wl_add(l, 0, "No doubled word was found.");

        return;
    }

    wl_addf(l, 0, "Doubled words: %d (the pair is in square brackets)",
            r->doubled);
    wl_list(l, &r->doubled_list, r->doubled);
}


void
wwb_report(const WwbResult *r, int what, const char *scope, const char *lang,
           WwbLines *out)
{
    memset(out, 0, sizeof *out);

    if (what == WWB_FULL || what == WWB_GRADES) {
        rep_summary(r, scope, lang, out);
    }

    if (what == WWB_FULL) {
        rep_phrases(r, out);
        rep_sentences(r, out);
        rep_doubled(r, out);

        return;
    }

    if (what == WWB_GRADES) {
        return;
    }

    /* A report of one kind begins with what was analysed. */
    int at = out->n;

    if (what == WWB_PHRASES) {
        rep_phrases(r, out);
    } else if (what == WWB_SENTENCES) {
        rep_sentences(r, out);
    } else {
        rep_doubled(r, out);
    }

    WwbLines head;

    memset(&head, 0, sizeof head);
    rep_header(r, scope, lang, &head);

    /* The header lines go after the headline of the section. */
    WwbLine *v = xrealloc(out->v, usz(out->n + head.n + 1) * sizeof *v);
    int n = out->n;

    out->v = v;
    memmove(&v[at + 1 + head.n], &v[at + 1], usz(n - at - 1) * sizeof *v);

    for (int i = 0; i < head.n; i++) {
        v[at + 1 + i] = head.v[i];
    }

    out->n = n + head.n;
    out->cap = out->n;
    free(head.v);
}


/* ============================================================== document */

/* Add the text of a line and its line end to the column text of a block. */
static void
put_line(Block *b, const char *s)
{
    Text *t = &b->cols[0].text;

    for (; *s != '\0'; s++) {
        text_insert(t, t->n, tok_char(u8(*s)));
    }

    Tok nl;

    memset(&nl, 0, sizeof nl);
    nl.kind = TK_NL;
    text_insert(t, t->n, nl);
    b->dirty = 1;
}


/*
 * The report as a document: a headline is a section of its own and the lines
 * after it are the lines of one block, so that the screen does not rule a
 * line between every two findings.
 */
Doc *
wwb_report_doc(const WwbLines *l)
{
    Doc *d = doc_new(1);
    int at = d->nitems - 1; /* the Minus item: new items go before it */
    int first = 1;
    Block *cur = NULL; /* the block of the lines of the section */

    for (int i = 0; i < l->n; i++) {
        if (l->v[i].headline != 0) {
            Block *h;

            if (first != 0) {
                /* The first headline is the block that doc_new made. */
                h = d->items[3].blk;
                text_delete(&h->cols[0].text, 0, h->cols[0].text.n);
                first = 0;
            } else {
                doc_insert_item(d, at++, IT_SECT, NULL);
                h = block_new(1);
                doc_insert_item(d, at++, IT_BLOCK, h);
            }

            put_line(h, l->v[i].s);
            cur = NULL;

            continue;
        }

        if (cur == NULL) {
            cur = block_new(1);
            doc_insert_item(d, at++, IT_BLOCK, cur);
        }

        put_line(cur, l->v[i].s);
    }

    d->modified = 0;

    return d;
}


/* =============================================================== position */
int
wwb_locate(const Doc *d, long pos, int *item, int *col, int *tok)
{
    long cnt = 0;

    if (pos < 1) {
        return -1;
    }

    for (int i = 0; i < d->nitems; i++) {
        const Item *it = &d->items[i];

        if (it->type != IT_BLOCK || it->blk == NULL) {
            continue;
        }

        for (int c = 0; c < it->blk->ncols; c++) {
            const Text *t = &it->blk->cols[c].text;

            for (int k = 0; k < t->n; k++) {
                if (t->v[k].kind == TK_CHAR && ++cnt == pos) {
                    /*
                     * A keycap that comes just before the character is the
                     * first word of a sentence that begins with it: the place
                     * is the keycap (see keycap_words in wwb.c).
                     */
                    int first = k;

                    while (first > 0 && t->v[first - 1].kind == TK_MARKER &&
                           tok_mtype(&t->v[first - 1]) == 37) {
                        first--;
                    }

                    *item = i;
                    *col = c;
                    *tok = first;

                    return 0;
                }
            }
        }
    }

    return -1;
}


long
wwb_line_pos(const char *line)
{
    long v = 0;
    int digits = 0;

    if (strncmp(line, "Pos ", 4) != 0) {
        return -1;
    }

    for (const char *s = line + 4; is_digit(u8(*s)); s++) {
        v = v * 10 + (*s - '0');
        digits++;

        if (digits > 12) {
            return -1;
        }
    }

    return digits > 0 ? v : -1;
}
