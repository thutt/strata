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
 * wwb.c - the Writing Aids: the text, the counts, the grades and the
 * findings.  wwbrep.c makes the report document from the result.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "log.h"
#include "marker.h"
#include "util.h"
#include "wwb.h"

/* ============================================================ memory */
static void *
xrealloc(void *p, size_t n)
{
    void *q = realloc(p, n != 0 ? n : 1);

    if (q == NULL) {
        log_fatal(1, "wwb: out of memory allocating %zu bytes", n);
    }

    return q;
}


static char *
xstrdup(const char *s)
{
    size_t n = strlen(s);
    char *p = xrealloc(NULL, n + 1);

    memcpy(p, s, n + 1);

    return p;
}


/* ====================================================== the text model */

/* Is the byte a letter?  The letters of the code page 437 are included. */
static int
is_letter(int c)
{
    return is_alpha(c) || (c >= 0x80 && c <= 0xA5) || c == 0xE1;
}


/* Is the byte a letter or a digit? */
static int
is_wordch(int c)
{
    return is_letter(c) || is_digit(c);
}


/* Is the byte a capital letter?  The accented capitals are included. */
static int
is_capital(int c)
{
    return (c >= 'A' && c <= 'Z') || c == 0x80 || c == 0x8E || c == 0x8F ||
           c == 0x90 || c == 0x99 || c == 0x9A || c == 0xA5;
}


/* The state of the paragraph that is being made. */
typedef struct {
    WwbText *t;
    int open; /* a paragraph has begun */
    int item;
    int col;
    int headline;
    int sect;
    int begin; /* the offset where the paragraph begins */
    int last; /* the last byte that is not a space, or 0 */
    int real; /* the paragraph holds a character that is not a keycap's */
    int in_key; /* the bytes that are put are the legend of a keycap */
} Tx;


static void
tx_room(WwbText *t, int more)
{
    if (t->n + more + 2 > t->cap) {
        t->cap = t->cap == 0 ? 4096 : t->cap * 2;

        while (t->n + more + 2 > t->cap) {
            t->cap *= 2;
        }

        t->buf = xrealloc(t->buf, usz(t->cap));
        t->pos = xrealloc(t->pos, usz(t->cap) * sizeof *t->pos);
        t->key = xrealloc(t->key, usz(t->cap) * sizeof *t->key);
    }
}


/* Begin a paragraph with the data of its block. */
static void
tx_begin(Tx *x, int item, int col, int headline, int sect)
{
    x->open = 1;
    x->item = item;
    x->col = col;
    x->headline = headline;
    x->sect = sect;
    x->begin = x->t->n;
    x->last = 0;
    x->real = 0;
}


/* End the paragraph: it is kept when it holds text. */
static void
tx_end(Tx *x)
{
    WwbText *t = x->t;

    if (x->open == 0) {
        return;
    }

    int len = t->n - x->begin;

    while (len > 0 && t->buf[x->begin + len - 1] == ' ') {
        len--;
    }

    t->n = x->begin + len;

    if (len > 0 && x->real != 0) {
        tx_room(t, 1);
        t->buf[t->n] = '\0';
        t->pos[t->n] = 0;
        t->key[t->n] = 0;
        t->n++;

        if (t->npara == t->cappara) {
            t->cappara = t->cappara == 0 ? 64 : t->cappara * 2;
            t->para = xrealloc(t->para, usz(t->cappara) * sizeof *t->para);
        }

        WwbPara *p = &t->para[t->npara++];

        p->start = x->begin;
        p->len = len;
        p->item = x->item;
        p->col = x->col;
        p->headline = x->headline;
        p->sect = x->sect;
    } else {
        t->n = x->begin;
    }

    x->begin = t->n;
    x->last = 0;
    x->real = 0;
}


/* Add a byte with its position: runs of spaces become one space. */
static void
tx_put(Tx *x, int c, long pos)
{
    WwbText *t = x->t;

    if (x->open == 0) {
        return;
    }

    if (c == ' ') {
        if (t->n == x->begin || t->buf[t->n - 1] == ' ') {
            return;
        }

        tx_room(t, 1);
        t->buf[t->n] = ' ';
        t->pos[t->n] = 0;
        t->key[t->n] = 0;
        t->n++;

        return;
    }

    tx_room(t, 1);
    t->buf[t->n] = chr(c);
    t->pos[t->n] = pos;
    t->key[t->n] = x->in_key != 0 ? 1 : 0;
    t->n++;
    x->last = c;

    if (x->in_key == 0) {
        x->real = 1;
    }
}


/*
 * A line end.  It ends the paragraph when the line ends a sentence (the last
 * character is . ! ? or a closing quote or bracket after one), when the line
 * is empty, or when the next line does not begin with a lower case letter: a
 * line of a list, of a listing or of an address is a line of its own, and a
 * sentence goes on across a line end only where the next line continues it.
 * next is the first character of the next line (0 when there is none).
 */
static void
tx_nl(Tx *x, int next)
{
    WwbText *t = x->t;

    if (x->open == 0) {
        return;
    }

    if (t->n == x->begin) {
        return;
    }

    int k = t->n - 1;

    while (k >= x->begin && (t->buf[k] == '"' || t->buf[k] == '\'' ||
                             t->buf[k] == ')' || t->buf[k] == ']')) {
        k--;
    }

    int ends = k >= x->begin && (t->buf[k] == '.' || t->buf[k] == '!' ||
                                 t->buf[k] == '?');

    if (ends != 0 || next < 'a' || next > 'z') {
        int item = x->item;
        int col = x->col;
        int hl = x->headline;
        int sect = x->sect;

        tx_end(x);
        tx_begin(x, item, col, hl, sect);

        return;
    }

    tx_put(x, ' ', 0);
}


/* The text-indent character of the format: 1A, the end of a hanging label. */
#define INDENT_CTRL 0x1A


/*
 * A tab or a text-indent character.  After text it separates two cells of a
 * row, such as a term and its definition (the label of a hanging indent) or
 * a name and its description: the text before it is a paragraph of its own,
 * so that the cells are not read as one sentence.  Before any text it is an
 * indent and is a space.
 */
static void
tx_tab(Tx *x)
{
    if (x->open == 0) {
        return;
    }

    if (x->last == 0) {
        tx_put(x, ' ', 0);

        return;
    }

    int item = x->item;
    int col = x->col;
    int hl = x->headline;
    int sect = x->sect;

    tx_end(x);
    tx_begin(x, item, col, hl, sect);
}


/* The first character of the line after the token k, or 0. */
static int
next_line_char(const Text *tx, int k)
{
    for (int i = k + 1; i < tx->n; i++) {
        const Tok *tk = &tx->v[i];

        if (tk->kind == TK_CHAR && tk->a != ' ') {
            return tk->a;
        }

        if (tk->kind == TK_NL || tk->kind == TK_MARKER) {
            return 0;
        }
    }

    return 0;
}


static WwbText *
text_new(void)
{
    return xrealloc(NULL, sizeof(WwbText));
}


static void
txt_zero(WwbText *t)
{
    memset(t, 0, sizeof *t);
}


/* The index of the section number str in the table of the text. */
static int
text_sect(WwbText *t, const char *str)
{
    if (t->nsects > 0 && strcmp(t->sects[t->nsects - 1], str) == 0) {
        return t->nsects - 1;
    }

    if ((t->nsects & 15) == 0) {
        t->sects = xrealloc(t->sects, usz(t->nsects + 16) * sizeof *t->sects);
    }

    t->sects[t->nsects] = xstrdup(str);

    return t->nsects++;
}


/* The number of a section as sect_number of the Editor makes it. */
static void
sect_string(const int *cnt, int depth, int structured, char *buf, size_t cap)
{
    int from = structured != 0 ? 1 : 0;
    size_t o = 0;

    buf[0] = '\0';

    if (depth < from) {
        str_copy(buf, cap, "1");

        return;
    }

    for (int l = from; l <= depth && l <= SECT_MAXDEPTH && o + 12 < cap; l++) {
        int w = snprintf(buf + o, cap - o, l == from ? "%d" : ".%d", cnt[l]);

        o += usz(w);
    }
}


/*
 * A keycap prints its legend, which a reader reads as words of the sentence
 * ("Ctrl-H opens ..."); it is the one kind of marker that is read.  The
 * legend has no character number of its own: its words take the number of the
 * character that follows the marker, where Go To puts the cursor.
 */
static void
keycap_words(Tx *x, const Tok *k, long pos)
{
    char buf[200];

    if (marker_render(k, buf, (int) sizeof buf) != MR_KEYCAP) {
        return;
    }

    /* The box of the keycap has a space on both sides: they are not text. */
    const char *c = buf;
    const char *e = buf + strlen(buf);

    while (c < e && *c == ' ') {
        c++;
    }

    while (e > c && e[-1] == ' ') {
        e--;
    }

    x->in_key = 1;

    for (; c < e; c++) {
        tx_put(x, u8(*c), *c == ' ' ? 0 : pos);
    }

    x->in_key = 0;
}


WwbText *
wwb_text_from_doc(const Doc *d, int lo, int hi)
{
    WwbText *t = text_new();
    Tx x;
    int cnt[SECT_MAXDEPTH + 1];
    int depth = 0;
    int cur = -1; /* the index in t->sects of the section, or -1 */
    int have = 0; /* a section number is current */
    char num[SECT_NUMLEN];
    long pos = 0;

    txt_zero(t);
    memset(&x, 0, sizeof x);
    x.t = t;
    memset(cnt, 0, sizeof cnt);
    num[0] = '\0';

    for (int i = 0; i < d->nitems; i++) {
        const Item *it = &d->items[i];

        if (it->type == IT_PLUS) {
            depth++;

            if (depth >= 0 && depth <= SECT_MAXDEPTH) {
                cnt[depth] = 0;
            }

            have = 0;
            cur = -1;
        } else if (it->type == IT_MINUS) {
            depth--;
            have = 0;
            cur = -1;
        } else if (it->type == IT_SECT) {
            if (depth >= 0 && depth <= SECT_MAXDEPTH) {
                cnt[depth]++;
            }

            sect_string(cnt, depth, d->structured, num, sizeof num);
            have = 1;
            cur = -1;
        } else if (it->type == IT_BLOCK && it->blk != NULL) {
            int in = i >= lo && i <= hi;
            int hl = d->structured != 0 && i > 0 &&
                     d->items[i - 1].type == IT_SECT;

            if (in != 0 && cur < 0) {
                cur = text_sect(t, have != 0 ? num : "-");
            }

            for (int c = 0; c < it->blk->ncols; c++) {
                const Text *tx = &it->blk->cols[c].text;

                if (in != 0) {
                    tx_begin(&x, i, c, hl, cur);
                }

                for (int k = 0; k < tx->n; k++) {
                    const Tok *tk = &tx->v[k];

                    if (tk->kind == TK_CHAR) {
                        pos++;

                        if (in != 0) {
                            tx_put(&x, tk->a, pos);
                        }
                    } else if (in != 0 && tk->kind == TK_MARKER &&
                               tok_mtype(tk) == 37) {
                        keycap_words(&x, tk, pos + 1);
                    } else if (in != 0 && tk->kind == TK_TAB) {
                        tx_tab(&x);
                    } else if (in != 0 && tk->kind == TK_NL) {
                        tx_nl(&x, next_line_char(tx, k));
                    } else if (in != 0 && tk->kind == TK_CTRL &&
                               tk->a == INDENT_CTRL) {
                        tx_tab(&x);
                    } else if (in != 0 && tk->kind == TK_CTRL &&
                               tk->a == NBSP_CTRL) {
                        tx_put(&x, ' ', 0);
                    }
                }

                if (in != 0) {
                    tx_end(&x);
                    x.open = 0;
                }
            }
        }
    }

    return t;
}


WwbText *
wwb_text_from_string(const char *s)
{
    WwbText *t = text_new();
    Tx x;
    long pos = 0;
    const char *p = s;
    int sect;
    int line_start = 1;

    txt_zero(t);
    memset(&x, 0, sizeof x);
    x.t = t;
    sect = text_sect(t, "1");
    tx_begin(&x, 0, 0, 0, sect);

    while (*p != '\0') {
        if (line_start != 0 && p[0] == '#' && p[1] == ' ') {
            tx_end(&x);
            tx_begin(&x, 0, 0, 1, sect);
            p += 2;

            while (*p != '\0' && *p != '\n') {
                pos++;
                tx_put(&x, u8(*p), pos);
                p++;
            }

            tx_end(&x);
            tx_begin(&x, 0, 0, 0, sect);

            if (*p == '\n') {
                p++;
            }

            continue;
        }

        if (*p == '\t') {
            tx_tab(&x);
            line_start = 0;
            p++;

            continue;
        }

        if (*p == '\n') {
            const char *q = p + 1;

            while (*q == ' ') {
                q++;
            }

            tx_nl(&x, u8(*q));
            line_start = 1;
            p++;

            continue;
        }

        line_start = 0;
        pos++;
        tx_put(&x, u8(*p), pos);
        p++;
    }

    tx_end(&x);

    return t;
}


void
wwb_text_free(WwbText *t)
{
    if (t == NULL) {
        return;
    }

    for (int i = 0; i < t->nsects; i++) {
        free(t->sects[i]);
    }

    free(t->sects);
    free(t->para);
    free(t->pos);
    free(t->key);
    free(t->buf);
    free(t);
}


/* ============================================================ syllables */

/* The words that the rules count wrongly, with their syllables. */
typedef struct {
    const char *word;
    int n;
} SylWord;

static const SylWord syl_words[] = {
    {"acre", 2},       {"anxiety", 4},    {"anywhere", 2},   {"being", 2},
    {"business", 2},   {"centre", 2},     {"client", 2},     {"create", 2},
    {"created", 3},    {"creates", 2},    {"creating", 3},   {"creation", 3},
    {"creative", 3},   {"creator", 3},    {"diet", 2},       {"doing", 2},
    {"elsewhere", 2},  {"evening", 2},    {"every", 2},      {"everybody", 4},
    {"everyone", 3},   {"everything", 3},  {"everywhere", 3}, {"fibre", 2},
    {"fluid", 2},      {"giant", 2},      {"going", 2},      {"idea", 3},
    {"ideal", 3},      {"ideas", 3},      {"lion", 2},       {"lustre", 2},
    {"metre", 2},      {"nowhere", 2},    {"people", 2},     {"poem", 2},       {"poet", 2},
    {"poetic", 3},     {"poetry", 3},     {"quiet", 2},      {"react", 2},
    {"reaction", 3},   {"reactions", 3},  {"reactor", 3},    {"real", 2},
    {"reality", 4},    {"realize", 3},    {"realized", 3},   {"realizes", 3},
    {"recreate", 3},   {"ruin", 2},       {"science", 2},    {"sciences", 3},
    {"scientific", 4}, {"scientist", 3},  {"society", 4},    {"somewhere", 2},
    {"theater", 3},    {"theatre", 3},    {"variety", 4},    {"violence", 3}};

#define SYL_WORDS ((int) (sizeof syl_words / sizeof syl_words[0]))


/* Is the letter w[i] a vowel?  A y is one unless it begins the word or a vowel follows. */
static int
syl_vowel(const char *w, int i, int n)
{
    char c = w[i];

    if (c == 'a' || c == 'e' || c == 'i' || c == 'o' || c == 'u') {
        return 1;
    }

    if (c != 'y' || i == 0) {
        return 0;
    }

    if (i + 1 < n) {
        char d = w[i + 1];

        if (d == 'a' || d == 'e' || d == 'i' || d == 'o' || d == 'u') {
            return 0;
        }
    }

    return 1;
}


static int
syl_in(char c, const char *set)
{
    return strchr(set, c) != NULL && c != '\0';
}


/* The syllables of the lower case letters w[0..n). */
static int
syl_letters(const char *w, int n)
{
    int groups = 0;
    int splits = 0;
    int prev = 0;

    for (int i = 0; i < n; i++) {
        int v = syl_vowel(w, i, n);

        if (v != 0 && prev == 0) {
            groups++;
        }

        prev = v;
    }

    /* The silent e of the end and the endings es and ed. */
    if (groups > 1 && n >= 3) {
        if (w[n - 1] == 'e' && syl_vowel(w, n - 2, n) == 0) {
            if (!(w[n - 2] == 'l' && syl_vowel(w, n - 3, n) == 0)) {
                groups--;
            }
        } else if (w[n - 2] == 'e' && w[n - 1] == 's' &&
                   syl_vowel(w, n - 3, n) == 0) {
            int keep = syl_in(w[n - 3], "sxzcg") ||
                       (w[n - 3] == 'h' && n >= 4 &&
                        syl_in(w[n - 4], "sc")) ||
                       (w[n - 3] == 'l' && n >= 4 &&
                        syl_vowel(w, n - 4, n) == 0);

            if (keep == 0) {
                groups--;
            }
        } else if (w[n - 2] == 'e' && w[n - 1] == 'd' &&
                   syl_vowel(w, n - 3, n) == 0) {
            int keep = w[n - 3] == 't' || w[n - 3] == 'd' ||
                       (w[n - 3] == 'l' && n >= 4 && w[n - 4] != 'l' &&
                        syl_vowel(w, n - 4, n) == 0);

            if (keep == 0) {
                groups--;
            }
        }
    }

    /* Two vowels that are two syllables. */
    for (int i = 0; i + 1 < n; i++) {
        char a = w[i];
        char b = w[i + 1];
        char before = i > 0 ? w[i - 1] : '\0';
        char after = i + 2 < n ? w[i + 2] : '\0';

        if (a == 'i' && b == 'a' && !syl_in(before, "ctsgx")) {
            splits++;
        } else if (a == 'i' && b == 'o' && after != 'n' && after != 'u' &&
                   !syl_in(before, "ctsgx")) {
            splits++;
        } else if (a == 'u' && b == 'a' && !syl_in(before, "qg")) {
            splits++;
        } else if (a == 'u' && b == 'o' && before != 'q') {
            splits++;
        } else if (a == 'e' && b == 'o' && after != 'n' && after != 'u') {
            splits++;
        } else if (a == 'i' && b == 'o' && after == 'u' &&
                   !syl_in(before, "ctsgx")) {
            splits++;
        }
    }

    /* The ending ism is two syllables. */
    if ((n >= 4 && strcmp(w + n - 3, "ism") == 0) ||
        (n >= 5 && strcmp(w + n - 4, "isms") == 0)) {
        splits++;
    }

    int total = groups + splits;

    return total < 1 ? 1 : total;
}


/* The syllables of one part of a word (no hyphen in it). */
static int
syl_part(const char *p, int len)
{
    char w[80];
    int n = 0;

    for (int i = 0; i < len && n < 78; i++) {
        int c = u8(p[i]);

        if (is_alpha(c)) {
            w[n++] = chr(to_lower(c));
        } else if (c >= 0x80 && is_letter(c)) {
            w[n++] = 'e';
        }
    }

    w[n] = '\0';

    if (n == 0) {
        return 1;
    }

    for (int i = 0; i < SYL_WORDS; i++) {
        if (strcmp(syl_words[i].word, w) == 0) {
            return syl_words[i].n;
        }
    }

    /* A plural or possessive of an excepted word. */
    if (n > 3 && w[n - 1] == 's') {
        for (int i = 0; i < SYL_WORDS; i++) {
            if (strncmp(syl_words[i].word, w, usz(n - 1)) == 0 &&
                syl_words[i].word[n - 1] == '\0') {
                return syl_words[i].n;
            }
        }
    }

    return syl_letters(w, n);
}


int
wwb_syllables(const char *word)
{
    int total = 0;
    const char *s = word;

    while (*s != '\0') {
        const char *e = s;

        while (*e != '\0' && *e != '-') {
            e++;
        }

        if (e > s) {
            total += syl_part(s, plen(e, s));
        }

        s = *e == '-' ? e + 1 : e;
    }

    return total < 1 ? 1 : total;
}


/* ========================================================= the analysis */

typedef struct {
    int off; /* the offset of the word in the buffer */
    int len;
    int lo; /* the offset of the lower case copy in the pool */
    int letters;
    int syl;
} Word;

typedef struct {
    int w0;
    int nw;
    int para;
} Sent;

typedef struct {
    const WwbText *t;
    Word *w;
    int nw;
    int capw;
    char *pool;
    int npool;
    int cappool;
    Sent *s;
    int ns;
    int caps;
} An;


/* Abbreviations that never end a sentence. */
static const char *const abbrev[] = {
    "mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "mt", "gen", "col",
    "lt", "capt", "sgt", "rep", "sen", "gov", "hon", "rev", "fig", "figs",
    "vs", "cf", "eq", "eqs", "sec", "chap", "ch", "vol", "pp", "p", "approx",
    "dept", "est", "min", "max", "jan", "feb", "mar", "apr", "jun", "jul",
    "aug", "sep", "sept", "oct", "nov", "dec", "ed", "eds", "trans", "ref",
    "refs", "al", "inc", "ltd", "co", "corp", "ave", "blvd", "rd", "ex",
    "viz", "ibid", "op", "cit", NULL};


static void
an_word(An *a, int off, int len)
{
    int n = 0;
    char buf[80];

    if (a->nw == a->capw) {
        a->capw = a->capw == 0 ? 1024 : a->capw * 2;
        a->w = xrealloc(a->w, usz(a->capw) * sizeof *a->w);
    }

    if (a->npool + len + 2 > a->cappool) {
        a->cappool = a->cappool == 0 ? 8192 : a->cappool * 2;

        while (a->npool + len + 2 > a->cappool) {
            a->cappool *= 2;
        }

        a->pool = xrealloc(a->pool, usz(a->cappool));
    }

    Word *w = &a->w[a->nw++];

    w->off = off;
    w->len = len;
    w->lo = a->npool;
    w->letters = 0;

    for (int i = 0; i < len; i++) {
        int c = u8(a->t->buf[off + i]);

        a->pool[a->npool++] = chr(to_lower(c));

        if (is_wordch(c)) {
            w->letters++;
        }

        if (n < 78) {
            buf[n++] = chr(c);
        }
    }

    a->pool[a->npool++] = '\0';
    buf[n] = '\0';
    w->syl = wwb_syllables(buf);
}


/*
 * Does the sentence end after this chunk?  The chunk is c[0..len) and the
 * next chunk is nx[0..nlen), or NULL at the end of the paragraph.
 */
static int
chunk_ends(const char *c, int len, const char *nx, int nlen)
{
    int a = 0;
    int b = len;
    int punct_only = 0;

    while (a < len && !is_wordch(u8(c[a]))) {
        a++;
    }

    while (b > a && !is_wordch(u8(c[b - 1]))) {
        b--;
    }

    if (a >= b) {
        /*
         * A chunk of punctuation only is the full stop, question mark or
         * exclamation mark that follows a marker, as in a reference to a
         * section; it ends the sentence like the mark at the end of a word.
         * The whole chunk is searched for the mark.
         */
        a = 0;
        b = 0;
        punct_only = 1;
    }

    /*
     * The mark that ends the sentence is the last character of the chunk
     * once the closing quotes and brackets are left out: a comma, a colon or
     * a semicolon after it (Sided?, or ..., or ?"; ) means that the sentence
     * goes on.
     */
    int last = len - 1;
    int dot_only = 1;

    while (last >= b && (c[last] == '"' || c[last] == '\'' ||
                         c[last] == ')' || c[last] == ']' ||
                         c[last] == '}')) {
        last--;
    }

    if (last < b || (c[last] != '.' && c[last] != '!' && c[last] != '?')) {
        return 0;
    }

    for (int i = b; i < len; i++) {
        if (c[i] == '!' || c[i] == '?') {
            dot_only = 0;
        }
    }

    /*
     * The full stop of an abbreviation, an initial or dotted letters follows
     * the word at once: a bracket or a sign between the word and the stop
     * (REV). or [C]. or Z%". ) makes it the end of the sentence.  An initial
     * is a capital letter alone (J.), not one that follows a sign (^M.).
     */
    int stop_at_word = a < b && c[b] == '.';
    int lead_plain = 1;

    for (int i = 0; i < a; i++) {
        if (c[i] != '"' && c[i] != '\'' && c[i] != '(' && c[i] != '[' &&
            c[i] != '{') {
            lead_plain = 0;
        }
    }

    if (nx != NULL) {
        int k = 0;
        int quote = 0;

        if (nlen > 0 && nx[0] == '"') {
            quote = 1;
        }

        while (k < nlen && (nx[k] == '"' || nx[k] == '\'' || nx[k] == '(' ||
                            nx[k] == '[' || nx[k] == '{')) {
            k++;
        }

        /*
         * A mark alone (after a marker) ends the sentence only before a
         * capital or a digit: in a list of signs (. ' |) a quote or a
         * bracket is a sign too.
         */
        int ok;

        if (punct_only != 0) {
            ok = k < nlen && (is_capital(u8(nx[k])) || is_digit(u8(nx[k])));
        } else {
            ok = quote != 0 || k >= nlen || is_capital(u8(nx[k])) ||
                 is_digit(u8(nx[k]));
        }

        if (ok == 0) {
            return 0;
        }

        if (dot_only != 0 && stop_at_word != 0) {
            char low[24];
            int n = 0;

            for (int i = a; i < b && n < 22; i++) {
                low[n++] = chr(to_lower(u8(c[i])));
            }

            low[n] = '\0';

            if (n == 1 && is_capital(u8(c[a])) && lead_plain != 0) {
                return 0;
            }

            /* Dotted letters: e.g, i.e, u.s, a.m. */
            int dotted = n >= 3;

            for (int i = 0; i < n && dotted != 0; i++) {
                if (i % 2 == 0) {
                    dotted = is_alpha(u8(low[i])) ? 1 : 0;
                } else {
                    dotted = low[i] == '.' ? 1 : 0;
                }
            }

            if (dotted != 0 && n % 2 == 1) {
                return 0;
            }

            for (int i = 0; abbrev[i] != NULL; i++) {
                if (strcmp(abbrev[i], low) == 0) {
                    return 0;
                }
            }

            if (strcmp(low, "no") == 0 && nlen > 0 && is_digit(u8(nx[0]))) {
                return 0;
            }
        }
    }

    return 1;
}


/* Is the sentence a sentence: does a word of it hold a letter? */
static int
sent_real(const An *a, int w0, int nw)
{
    for (int i = w0; i < w0 + nw; i++) {
        for (int k = 0; k < a->w[i].len; k++) {
            if (is_letter(u8(a->t->buf[a->w[i].off + k]))) {
                return 1;
            }
        }
    }

    return 0;
}


static void
an_close(An *a, int para, int w0, int *paras_real)
{
    int nw = a->nw - w0;

    if (nw <= 0) {
        return;
    }

    if (sent_real(a, w0, nw) == 0) {
        a->nw = w0;

        return;
    }

    if (a->ns == a->caps) {
        a->caps = a->caps == 0 ? 256 : a->caps * 2;
        a->s = xrealloc(a->s, usz(a->caps) * sizeof *a->s);
    }

    a->s[a->ns].w0 = w0;
    a->s[a->ns].nw = nw;
    a->s[a->ns].para = para;
    a->ns++;
    *paras_real = 1;
}


/* The words of the chunk c[0..len): a word is cut at two hyphens or more. */
static void
chunk_words(An *a, int base, const char *c, int len)
{
    int s = 0;
    int e = len;

    while (s < e && !is_wordch(u8(c[s]))) {
        s++;
    }

    while (e > s && !is_wordch(u8(c[e - 1]))) {
        e--;
    }

    int from = s;

    for (int i = s; i < e; i++) {
        if (c[i] == '-' && i + 1 < e && c[i + 1] == '-') {
            if (i > from) {
                an_word(a, base + from, i - from);
            }

            while (i < e && c[i] == '-') {
                i++;
            }

            from = i;
            i--;
        }
    }

    if (e > from) {
        an_word(a, base + from, e - from);
    }
}


/* Split the paragraph into sentences and words. */
static void
an_paragraph(An *a, int pi, int *paras_real)
{
    const WwbPara *p = &a->t->para[pi];
    const char *s = a->t->buf + p->start;
    int w0 = a->nw;
    int i = 0;
    int real = 0;

    while (i < p->len) {
        while (i < p->len && s[i] == ' ') {
            i++;
        }

        int cs = i;

        while (i < p->len && s[i] != ' ') {
            i++;
        }

        if (i == cs) {
            break;
        }

        int ce = i;
        int ns = i;

        while (ns < p->len && s[ns] == ' ') {
            ns++;
        }

        int ne = ns;

        while (ne < p->len && s[ne] != ' ') {
            ne++;
        }

        chunk_words(a, p->start + cs, s + cs, ce - cs);

        const char *nx = ne > ns ? s + ns : NULL;
        int ends = chunk_ends(s + cs, ce - cs, nx, ne - ns);

        if (ends != 0) {
            an_close(a, pi, w0, &real);
            w0 = a->nw;
        }
    }

    an_close(a, pi, w0, &real);
    *paras_real += real;
}


/* ----------------------------------------------------------- the lists */
static void
list_add(WwbList *l, long pos, long end, int kind, const char *sect,
         int words, const char *text)
{
    if (l->n == l->cap) {
        l->cap = l->cap == 0 ? 16 : l->cap * 2;
        l->v = xrealloc(l->v, usz(l->cap) * sizeof *l->v);
    }

    l->v[l->n].pos = pos;
    l->v[l->n].end = end;
    l->v[l->n].kind = kind;
    l->v[l->n].sect = xstrdup(sect);
    l->v[l->n].words = words;
    l->v[l->n].text = xstrdup(text);
    l->n++;
}


static void
list_free(WwbList *l)
{
    for (int i = 0; i < l->n; i++) {
        free(l->v[i].sect);
        free(l->v[i].text);
    }

    free(l->v);
    memset(l, 0, sizeof *l);
}


void
wwb_result_free(WwbResult *r)
{
    if (r == NULL) {
        return;
    }

    list_free(&r->phrase_list);
    list_free(&r->long_list);
    list_free(&r->expletive_list);
    list_free(&r->passive_list);
    list_free(&r->doubled_list);
    free(r->longest_sect);
    free(r->shortest_sect);
    free(r);
}


/* The section number of the paragraph. */
static const char *
para_sect(const WwbText *t, int pi)
{
    int s = t->para[pi].sect;

    return s >= 0 && s < t->nsects ? t->sects[s] : "-";
}


/*
 * The words from i0 up to i1 (not included) as text of the document, one
 * space apart, cut at len bytes; the words in the range from m0 to m1 are in
 * square brackets.
 */
static void
words_text(const An *a, int i0, int i1, int m0, int m1, char *out, size_t cap)
{
    size_t o = 0;

    out[0] = '\0';

    for (int i = i0; i < i1 && o + 4 < cap; i++) {
        const Word *w = &a->w[i];
        int len = w->len;

        if (o > 0) {
            out[o++] = ' ';
        }

        if (i == m0 && m0 < m1) {
            out[o++] = '[';
        }

        for (int k = 0; k < len && o + 3 < cap; k++) {
            out[o++] = a->t->buf[w->off + k];
        }

        if (i == m1 - 1 && m0 < m1 && o + 2 < cap) {
            out[o++] = ']';
        }
    }

    out[o] = '\0';
}


/* ------------------------------------------------------------- phrases */
#define PH_TOKENS 12

typedef struct {
    char *tok[PH_TOKENS];
    int nt;
    int kind; /* WWB_PHRASE, WWB_NOTE or WWB_EXCEPTION */
    int ends;
    int user;
    const char *advice;
    char *own; /* the copy of the phrase that the tokens point into */
    char *adv_own; /* the advice of a user entry, which is allocated */
} PEntry;

typedef struct {
    PEntry *e;
    int n;
    int cap;
    int *bucket; /* the first entry of each hash, chained by next */
    int *next;
    int notes_on;
} Phr;

#define PH_HASH 2048


static unsigned
ph_hash(const char *s)
{
    unsigned h = 5381;

    for (; *s != '\0'; s++) {
        h = h * 33 + u8(*s);
    }

    return h % PH_HASH;
}


/* Add an entry made of the phrase text (words divided by spaces). */
static void
ph_add(Phr *p, const char *text, int kind, int ends, int user,
       const char *advice, char *adv_own)
{
    if (p->n == p->cap) {
        p->cap = p->cap == 0 ? 256 : p->cap * 2;
        p->e = xrealloc(p->e, usz(p->cap) * sizeof *p->e);
    }

    size_t len = strlen(text);
    char *copy = xrealloc(NULL, len + 1);

    memcpy(copy, text, len + 1);

    PEntry *e = &p->e[p->n];

    memset(e, 0, sizeof *e);
    e->kind = kind;
    e->ends = ends;
    e->user = user;
    e->advice = advice;
    e->adv_own = adv_own;
    e->own = copy;

    char *c = copy;

    while (*c != '\0' && e->nt < PH_TOKENS) {
        while (*c == ' ') {
            *c++ = '\0';
        }

        if (*c == '\0') {
            break;
        }

        e->tok[e->nt++] = c;

        while (*c != '\0' && *c != ' ') {
            c++;
        }
    }

    if (e->nt == 0) {
        free(copy);

        return;
    }

    p->n++;
}


static void
ph_free(Phr *p)
{
    for (int i = 0; i < p->n; i++) {
        free(p->e[i].own);

        free(p->e[i].adv_own);
    }

    free(p->e);
    free(p->bucket);
    free(p->next);
}


/* Make the string of lower case words of a line of the user file. */
static void
norm_phrase(const char *s, size_t len, char *out, size_t cap)
{
    size_t o = 0;
    int space = 1;

    for (size_t i = 0; i < len && o + 2 < cap; i++) {
        int c = to_lower(u8(s[i]));

        if (is_wordch(c) || c == '\'' || c == '-') {
            out[o++] = chr(c);
            space = 0;
        } else if (space == 0) {
            out[o++] = ' ';
            space = 1;
        }
    }

    while (o > 0 && out[o - 1] == ' ') {
        o--;
    }

    out[o] = '\0';
}


/* Is the phrase dismissed by a line of the user file? */
static int
dismissed(char **dis, int ndis, const char *phrase)
{
    for (int i = 0; i < ndis; i++) {
        if (strcmp(dis[i], phrase) == 0) {
            return 1;
        }
    }

    return 0;
}


/* Read the user file: add its phrases, take the dismissed ones. */
static void
ph_user(Phr *p, const char *user, char ***dis, int *ndis, int *notes)
{
    const char *s = user;

    while (s != NULL && *s != '\0') {
        const char *e = strchr(s, '\n');
        size_t len = e != NULL ? (size_t) (e - s) : strlen(s);
        char line[512];
        char norm[512];

        if (len >= sizeof line) {
            len = sizeof line - 1;
        }

        memcpy(line, s, len);
        line[len] = '\0';

        while (len > 0 && (line[len - 1] == '\r' || line[len - 1] == ' ')) {
            line[--len] = '\0';
        }

        const char *l = line;

        while (*l == ' ' || *l == '\t') {
            l++;
        }

        if (*l == '#' || *l == '\0') {
            /* A comment or an empty line. */
        } else if (strcmp(l, "+notes") == 0) {
            *notes = 1;
        } else if (*l == '!') {
            norm_phrase(l + 1, strlen(l + 1), norm, sizeof norm);

            if (norm[0] != '\0') {
                *dis = xrealloc(*dis, usz(*ndis + 1) * sizeof **dis);
                (*dis)[(*ndis)++] = xstrdup(norm);
            }
        } else {
            const char *bar = strchr(l, '|');
            size_t pl = bar != NULL ? (size_t) (bar - l) : strlen(l);

            norm_phrase(l, pl, norm, sizeof norm);

            if (norm[0] != '\0') {
                const char *adv = bar != NULL ? bar + 1 : "";

                while (*adv == ' ') {
                    adv++;
                }

                char *advice = xstrdup(adv[0] != '\0' ? adv :
                                       "A phrase of your own list.");

                ph_add(p, norm, WWB_PHRASE, 0, 1, advice, advice);
            }
        }

        s = e != NULL ? e + 1 : NULL;
    }
}


static Phr *
ph_build(const WwbOptions *o)
{
    Phr *p = xrealloc(NULL, sizeof *p);
    char **dis = NULL;
    int ndis = 0;
    int notes = o->notes;

    memset(p, 0, sizeof *p);

    /* The user entries come first: they are read for the dismissals. */
    ph_user(p, o->user, &dis, &ndis, &notes);

    int nuser = p->n;

    for (int i = 0; i < wwb_nphrases; i++) {
        const WwbPhrase *b = &wwb_phrases[i];

        if (dismissed(dis, ndis, b->phrase) != 0) {
            continue;
        }

        ph_add(p, b->phrase, b->flags & WWB_KIND_MASK,
               (b->flags & WWB_ENDS) != 0, 0, b->advice, NULL);
    }

    /* The user entries that a dismissal names are removed too. */
    int k = 0;

    for (int i = 0; i < p->n; i++) {
        if (i < nuser && p->e[i].nt > 0) {
            char joined[512];
            size_t jo = 0;

            joined[0] = '\0';

            for (int t = 0; t < p->e[i].nt; t++) {
                int w = snprintf(joined + jo, sizeof joined - jo, "%s%s",
                                 t > 0 ? " " : "", p->e[i].tok[t]);

                jo += usz(w);
            }

            if (dismissed(dis, ndis, joined) != 0) {
                free(p->e[i].own);
                free(p->e[i].adv_own);
                continue;
            }
        }

        p->e[k++] = p->e[i];
    }

    p->n = k;
    p->notes_on = notes;

    for (int i = 0; i < ndis; i++) {
        free(dis[i]);
    }

    free(dis);
    p->bucket = xrealloc(NULL, PH_HASH * sizeof *p->bucket);
    p->next = xrealloc(NULL, usz(p->n + 1) * sizeof *p->next);

    for (int i = 0; i < PH_HASH; i++) {
        p->bucket[i] = -1;
    }

    for (int i = 0; i < p->n; i++) {
        unsigned h = ph_hash(p->e[i].tok[0]);

        p->next[i] = p->bucket[h];
        p->bucket[h] = i;
    }

    return p;
}


/* Does the entry match at the word i of the sentence [w0, w0 + nw)? */
static int
ph_match(const An *a, const PEntry *e, int i, int w0, int nw)
{
    if (i + e->nt > w0 + nw) {
        return 0;
    }

    for (int t = 0; t < e->nt; t++) {
        const char *w = a->pool + a->w[i + t].lo;

        if (t == 0 && e->ends != 0) {
            size_t wl = strlen(w);
            size_t tl = strlen(e->tok[0]);

            if (wl < tl || strcmp(w + wl - tl, e->tok[0]) != 0) {
                return 0;
            }
        } else if (strcmp(w, e->tok[t]) != 0) {
            return 0;
        }
    }

    return 1;
}


/*
 * The entry of the longest match at the word i, or -1.  exc is the length
 * of the longest exception that begins at the word: the words that it covers
 * begin no match.
 */
static int
ph_best(const An *a, const Phr *p, int i, int w0, int nw, int *exc)
{
    int best = -1;
    unsigned h = ph_hash(a->pool + a->w[i].lo);

    *exc = 0;

    for (int k = p->bucket[h]; k >= 0; k = p->next[k]) {
        const PEntry *e = &p->e[k];

        if (e->ends != 0 || ph_match(a, e, i, w0, nw) == 0) {
            continue;
        }

        if (e->kind == WWB_EXCEPTION) {
            if (e->nt > *exc) {
                *exc = e->nt;
            }
        } else if (best < 0 || e->nt > p->e[best].nt ||
                   (e->nt == p->e[best].nt && e->user != 0 &&
                    p->e[best].user == 0)) {
            best = k;
        }
    }

    for (int k = 0; k < p->n; k++) {
        const PEntry *e = &p->e[k];

        if (e->ends == 0 || ph_match(a, e, i, w0, nw) == 0) {
            continue;
        }

        if (e->kind != WWB_EXCEPTION &&
            (best < 0 || e->nt > p->e[best].nt)) {
            best = k;
        }
    }

    return best;
}


/* ----------------------------------------------------- sentence checks */
static int
is_be(const char *w)
{
    static const char *const be[] = {"is", "are", "was", "were", "be", "been",
                                     "being", "am", NULL};

    for (int i = 0; be[i] != NULL; i++) {
        if (strcmp(be[i], w) == 0) {
            return 1;
        }
    }

    return 0;
}


static int
is_adverb(const char *w)
{
    static const char *const adv[] = {"not", "never", "also", "always",
                                      "still", "then", "often", "already",
                                      "just", "only", "even", "now", "n't",
                                      NULL};
    size_t n = strlen(w);

    for (int i = 0; adv[i] != NULL; i++) {
        if (strcmp(adv[i], w) == 0) {
            return 1;
        }
    }

    return n > 4 && strcmp(w + n - 2, "ly") == 0;
}


/* The participles that do not end in ed. */
static const char *const irregular[] = {
    "done", "made", "given", "taken", "seen", "known", "shown", "written",
    "found", "kept", "held", "built", "run", "set", "put", "read", "sent",
    "left", "lost", "told", "chosen", "drawn", "begun", "gone", "broken",
    "spoken", "stolen", "frozen", "driven", "eaten", "fallen", "forgotten",
    "hidden", "ridden", "risen", "shaken", "thrown", "grown", "beaten",
    "bitten", "forbidden", "forgiven", "proven", "woven", "worn", "torn",
    "born", "sworn", "sold", "paid", "said", "heard", "brought", "bought",
    "taught", "caught", "thought", "fought", "sought", "understood", "won",
    "led", "fed", "met", "shot", "hung", "struck", "stuck", "swept", "spent",
    "dealt", "felt", "meant", "lent", "bent", "become", "overcome", NULL};

/* Words that end in ed and are no participle. */
static const char *const not_ed[] = {
    "need", "indeed", "speed", "feed", "seed", "bleed", "breed", "proceed",
    "succeed", "exceed", "hundred", "naked", "sacred", "wicked", "red", "bed",
    "shed", "weed", "reed", "deed", "greed", "creed", "steed", "tweed",
    "embed", "sled", "bred", "fled", "wed", "led", "fed", "ted", "ned",
    "ahead", "instead", "bread", "dead", "head", "lead", "read", "thread",
    "spread", "tread", "dread", "overhead", "behead", "unneeded", NULL};


static int
in_list(const char *const *list, const char *w)
{
    for (int i = 0; list[i] != NULL; i++) {
        if (strcmp(list[i], w) == 0) {
            return 1;
        }
    }

    return 0;
}


/*
 * Participles that name a state and not an act: "A document is structured".
 * A word that begins with un and is at least six letters long ("unchanged",
 * "unused", "unnamed") is one too, so it is not on the list.
 */
static const char *const state_words[] = {"structured", NULL};


static int
is_participle(const char *w)
{
    size_t n = strlen(w);

    if (in_list(state_words, w) != 0 ||
        (n >= 6 && w[0] == 'u' && w[1] == 'n')) {
        return 0;
    }

    if (in_list(irregular, w) != 0) {
        return 1;
    }

    return n >= 4 && strcmp(w + n - 2, "ed") == 0 &&
           in_list(not_ed, w) == 0;
}


static int
is_nominal(const char *w)
{
    static const char *const stop[] = {"moment", "document", "element",
                                       "instrument", "segment", "comment",
                                       "nation", "station", "question",
                                       "section", "fiction", "motion",
                                       "notion", "portion", "option",
                                       "caution", "edition", "monument",
                                       "ornament", "garment", "cement",
                                       "fragment", "business", "witness",
                                       "darkness", "happiness", NULL};
    size_t n = strlen(w);

    if (n < 6 || in_list(stop, w) != 0) {
        return 0;
    }

    return strcmp(w + n - 4, "tion") == 0 || strcmp(w + n - 4, "ment") == 0 ||
           strcmp(w + n - 4, "ness") == 0 || strcmp(w + n - 3, "ity") == 0;
}


/*
 * The passive of the sentence: the word index of the form of to be, or -1;
 * part is the word index of the participle.
 */
static int
find_passive(const An *a, int w0, int nw, int *part)
{
    for (int i = w0; i < w0 + nw; i++) {
        if (is_be(a->pool + a->w[i].lo) == 0) {
            continue;
        }

        int k = i + 1;

        if (k < w0 + nw && is_adverb(a->pool + a->w[k].lo) != 0) {
            k++;
        }

        if (k < w0 + nw && is_participle(a->pool + a->w[k].lo) != 0) {
            *part = k;

            return i;
        }
    }

    return -1;
}


/* The words that deny that something exists. */
static int
is_none(const char *w)
{
    static const char *const none[] = {"no", "nothing", "none", "nobody",
                                       NULL};

    return in_list(none, w);
}


/* Does the sentence open with an expletive? */
static int
find_expletive(const An *a, int w0, int nw)
{
    const char *f = a->pool + a->w[w0].lo;

    if (nw < 2) {
        return 0;
    }

    if (strcmp(f, "there") == 0 || strcmp(f, "there's") == 0) {
        const char *s = a->pool + a->w[w0 + 1].lo;

        if (strcmp(f, "there's") == 0 || is_be(s) != 0) {
            /*
             * "There is no ..." and "There is nothing ..." say that
             * something does not exist, as a message or a definition does;
             * they are not the expletive that a rewrite improves.
             */
            if (nw > 2 && is_none(a->pool + a->w[w0 + 2].lo) != 0) {
                return 0;
            }

            return 1;
        }

        static const char *const modal[] = {"will", "would", "can", "could",
                                            "may", "might", "must", "should",
                                            NULL};

        return nw > 2 && in_list(modal, s) != 0 &&
               strcmp(a->pool + a->w[w0 + 2].lo, "be") == 0;
    }

    if (strcmp(f, "it") == 0 || strcmp(f, "it's") == 0) {
        int k = w0 + (strcmp(f, "it") == 0 ? 2 : 1);

        if (strcmp(f, "it") == 0 && is_be(a->pool + a->w[w0 + 1].lo) == 0) {
            return 0;
        }

        for (int j = k; j < w0 + nw && j < k + 5; j++) {
            const char *w = a->pool + a->w[j].lo;

            if (strcmp(w, "that") == 0 || strcmp(w, "who") == 0) {
                return 1;
            }
        }
    }

    return 0;
}


/* The byte of the text at the offset off, or 0 outside the text. */
static int
byte_at(const An *a, int off)
{
    if (off < 0 || off >= a->t->n) {
        return 0;
    }

    return u8(a->t->buf[off]);
}


/* Is the word a placeholder or an acronym: two capitals or more? */
static int
all_capitals(const An *a, const Word *w)
{
    int letters = 0;

    for (int k = 0; k < w->len; k++) {
        int c = u8(a->t->buf[w->off + k]);

        if (is_letter(c) != 0) {
            letters++;

            if (is_capital(c) == 0) {
                return 0;
            }
        }
    }

    return letters >= 2;
}


/* Has a byte of the word a keycap's legend? */
static int
in_keycap(const An *a, const Word *w)
{
    for (int k = 0; k < w->len; k++) {
        if (a->t->key[w->off + k] != 0) {
            return 1;
        }
    }

    return 0;
}


/*
 * Are the words i - 1 and i of the sentence a doubled word of running text?
 * The words are the same word twice, in the same case (or a capital first
 * word that begins the sentence), with nothing but a space between them: a
 * comma, a colon, a closing quote or the end of a cell between them make two
 * words of two statements ("Copy: copy to the library").  A word of one
 * letter, a placeholder in capitals, a number and the words of a keycap's
 * legend are not read, nor is a pair inside quotation marks, which quotes an
 * example on purpose ("the the").  "that that" and "had had" are left as the
 * rule always left them.
 */
static int
doubled_pair(const An *a, int i, int sentence_start)
{
    const Word *p = &a->w[i - 1];
    const Word *q = &a->w[i];
    const char *x = a->t->buf + p->off;
    const char *y = a->t->buf + q->off;
    int gap = p->off + p->len;

    if (p->len != q->len || p->letters < 2 || q->letters < 2 ||
        is_digit(u8(x[0])) != 0) {
        return 0;
    }

    /* The same word, whatever the case (the pool is in lower case). */
    if (strcmp(a->pool + p->lo, a->pool + q->lo) != 0 ||
        strcmp(a->pool + p->lo, "that") == 0 ||
        strcmp(a->pool + p->lo, "had") == 0) {
        return 0;
    }

    /* The same case; a capital first word is the start of the sentence. */
    if (memcmp(x, y, usz(p->len)) != 0) {
        int capital_start = sentence_start != 0 && is_capital(u8(x[0])) != 0 &&
                            is_capital(u8(y[0])) == 0;

        if (capital_start == 0) {
            return 0;
        }

        for (int k = 1; k < p->len; k++) {
            if (is_capital(u8(x[k])) != 0) {
                return 0;
            }
        }
    }

    if (all_capitals(a, p) != 0 || all_capitals(a, q) != 0 ||
        in_keycap(a, p) != 0 || in_keycap(a, q) != 0) {
        return 0;
    }

    /* Nothing but spaces between the two words. */
    if (q->off <= gap) {
        return 0;
    }

    for (int k = gap; k < q->off; k++) {
        if (a->t->buf[k] != ' ') {
            return 0;
        }
    }

    /* A quoted pair is an example. */
    int before = byte_at(a, p->off - 1);
    int after = byte_at(a, q->off + q->len);

    if (before == '"' || after == '"' || before == '\'' || after == '\'' ||
        before == '`') {
        return 0;
    }

    return 1;
}


/* ------------------------------------------------------------ analyse */
static void
add_finding_text(WwbList *l, int *count, long pos, long end, int kind,
                 const char *sect, int words, const char *text)
{
    (*count)++;
    list_add(l, pos, end, kind, sect, words, text);
}


/*
 * The rules that Setup turned off (the bits of off): their findings and counts
 * are dropped, so that the report and the markers do not have them (W145).
 * The grades and the counts of words and sentences are not findings and stay.
 */
static void
drop_rules_off(WwbResult *r, unsigned off)
{
    r->off = off;

    if ((off & WWB_KIND_BIT(WWB_K_LONG)) != 0) {
        list_free(&r->long_list);
        r->long_sentences = 0;
    }

    if ((off & WWB_KIND_BIT(WWB_K_EXPLETIVE)) != 0) {
        list_free(&r->expletive_list);
        r->expletives = 0;
    }

    if ((off & WWB_KIND_BIT(WWB_K_PASSIVE)) != 0) {
        list_free(&r->passive_list);
        r->passives = 0;
    }

    if ((off & WWB_KIND_BIT(WWB_K_DOUBLED)) != 0) {
        list_free(&r->doubled_list);
        r->doubled = 0;
    }

    if ((off & WWB_KIND_BIT(WWB_K_PHRASE)) != 0) {
        list_free(&r->phrase_list);
        r->phrases = 0;
    }
}


/*
 * The number of the last character of word i: the position of the last byte
 * of the word that has one (a byte of a keycap's legend has the position of
 * the character after the keycap).
 */
static long
word_end(const An *a, int i)
{
    const WwbText *t = a->t;

    for (int b = a->w[i].off + a->w[i].len - 1; b >= a->w[i].off; b--) {
        if (t->pos[b] > 0) {
            return t->pos[b];
        }
    }

    return t->pos[a->w[i].off];
}


void
wwb_sentences(const WwbText *t, WwbSentenceFn fn, void *ctx)
{
    An a;
    int paras_real = 0;

    memset(&a, 0, sizeof a);
    a.t = t;

    for (int pi = 0; pi < t->npara; pi++) {
        if (t->para[pi].headline == 0) {
            an_paragraph(&a, pi, &paras_real);
        }
    }

    for (int si = 0; si < a.ns; si++) {
        const Sent *s = &a.s[si];
        size_t cap = 8;

        for (int i = s->w0; i < s->w0 + s->nw; i++) {
            cap += usz(a.w[i].len) + 1;
        }

        char *txt = xrealloc(NULL, cap);

        words_text(&a, s->w0, s->w0 + s->nw, -1, -1, txt, cap);
        fn(ctx, t->pos[a.w[s->w0].off], para_sect(t, s->para), s->nw, s->para,
           txt);
        free(txt);
    }

    free(a.w);
    free(a.pool);
    free(a.s);
}


WwbResult *
wwb_analyse(const WwbText *t, const WwbOptions *o)
{
    WwbResult *r = xrealloc(NULL, sizeof *r);
    An a;
    int paras_real = 0;

    memset(r, 0, sizeof *r);
    memset(&a, 0, sizeof a);
    a.t = t;
    r->long_words = o->long_words > 0 ? o->long_words : WWB_LONG_WORDS;

    for (int pi = 0; pi < t->npara; pi++) {
        if (t->para[pi].headline == 0) {
            an_paragraph(&a, pi, &paras_real);
        }
    }

    r->paragraphs = paras_real;
    r->sentences = a.ns;
    r->words = a.nw;
    r->shortest = 0;

    Phr *ph = ph_build(o);

    r->notes_on = ph->notes_on;

    for (int i = 0; i < a.nw; i++) {
        r->letters += a.w[i].letters;
        r->syllables += a.w[i].syl;

        if (is_nominal(a.pool + a.w[i].lo) != 0) {
            r->nominalizations++;
        }
    }

    for (int si = 0; si < a.ns; si++) {
        const Sent *s = &a.s[si];
        long spos = t->pos[a.w[s->w0].off];
        const char *sect = para_sect(t, s->para);
        char text[600];
        char ctx[400];

        if (si == 0 || s->nw > r->longest) {
            r->longest = s->nw;
            r->longest_pos = spos;
            free(r->longest_sect);
            r->longest_sect = xstrdup(sect);
        }

        if (si == 0 || s->nw < r->shortest) {
            r->shortest = s->nw;
            r->shortest_pos = spos;
            free(r->shortest_sect);
            r->shortest_sect = xstrdup(sect);
        }

        if (s->nw < 14) {
            r->short_sentences++;
        }

        /* The long sentences. */
        if (s->nw > r->long_words) {
            words_text(&a, s->w0, s->w0 + 12, -1, -1, ctx, sizeof ctx);
            snprintf(text, sizeof text, "%d words: %s ...", s->nw, ctx);
            add_finding_text(&r->long_list, &r->long_sentences, spos,
                             word_end(&a, s->w0 + s->nw - 1), WWB_K_LONG,
                             sect, s->nw, text);
        }

        /* The expletive openers. */
        if (find_expletive(&a, s->w0, s->nw) != 0) {
            int e = s->nw < 10 ? s->w0 + s->nw : s->w0 + 10;

            words_text(&a, s->w0, e, -1, -1, ctx, sizeof ctx);
            snprintf(text, sizeof text, "%s%s", ctx,
                     s->nw > 10 ? " ..." : "");
            add_finding_text(&r->expletive_list, &r->expletives, spos,
                             word_end(&a, s->w0 + s->nw - 1),
                             WWB_K_EXPLETIVE, sect, 0, text);
        }

        /* The passives, as an estimate. */
        int part = 0;
        int pw = find_passive(&a, s->w0, s->nw, &part);

        if (pw >= 0) {
            int b = pw - s->w0 > 3 ? pw - 3 : s->w0;
            int e = pw + 4 < s->w0 + s->nw ? pw + 4 : s->w0 + s->nw;

            words_text(&a, b, e, pw, part + 1, ctx, sizeof ctx);
            snprintf(text, sizeof text, "%s%s%s", b > s->w0 ? "... " : "",
                     ctx, e < s->w0 + s->nw ? " ..." : "");
            add_finding_text(&r->passive_list, &r->passives,
                             t->pos[a.w[pw].off], word_end(&a, part),
                             WWB_K_PASSIVE, sect, 0, text);
        }

        /* The doubled words. */
        for (int i = s->w0 + 1; i < s->w0 + s->nw; i++) {
            if (doubled_pair(&a, i, i - 1 == s->w0) == 0) {
                continue;
            }

            int b = i - 1 - s->w0 > 3 ? i - 4 : s->w0;
            int e = i + 4 < s->w0 + s->nw ? i + 4 : s->w0 + s->nw;

            words_text(&a, b, e, i - 1, i + 1, ctx, sizeof ctx);
            snprintf(text, sizeof text, "%s%s%s", b > s->w0 ? "... " : "",
                     ctx, e < s->w0 + s->nw ? " ..." : "");
            add_finding_text(&r->doubled_list, &r->doubled,
                             t->pos[a.w[i - 1].off], word_end(&a, i),
                             WWB_K_DOUBLED, sect, 0, text);
        }

        /* The phrases. */
        int until = 0;

        for (int i = s->w0; i < s->w0 + s->nw; i++) {
            int exc = 0;
            int k = ph_best(&a, ph, i, s->w0, s->nw, &exc);
            int covered = i < until;

            if (i + exc > until) {
                until = i + exc;
            }

            /*
             * An exception stops the entries of its own length or less; an
             * entry that is longer than the exception stands.
             */
            if (k < 0 || covered != 0 ||
                (exc > 0 && ph->e[k].nt <= exc)) {
                continue;
            }

            const PEntry *e = &ph->e[k];
            int b = i - s->w0 > 3 ? i - 3 : s->w0;
            int f = i + e->nt + 3 < s->w0 + s->nw ? i + e->nt + 3 :
                                                    s->w0 + s->nw;

            if (e->kind == WWB_NOTE && ph->notes_on == 0) {
                r->notes_found++;
                i += e->nt - 1;

                continue;
            }

            words_text(&a, b, f, i, i + e->nt, ctx, sizeof ctx);
            snprintf(text, sizeof text, "%s%s%s -> %s",
                     b > s->w0 ? "... " : "", ctx,
                     f < s->w0 + s->nw ? " ..." : "", e->advice);
            add_finding_text(&r->phrase_list, &r->phrases, t->pos[a.w[i].off],
                             word_end(&a, i + e->nt - 1), WWB_K_PHRASE, sect,
                             0, text);
            i += e->nt - 1;
        }
    }

    if (r->words > 0 && r->sentences > 0) {
        double w = r->words;
        double n = r->sentences;
        double sy = r->syllables;
        double l = r->letters;

        r->kincaid = 11.8 * sy / w + 0.39 * w / n - 15.59;
        r->ari = 4.71 * l / w + 0.5 * w / n - 21.43;
        r->coleman = 5.88 * l / w - 29.5 * n / w - 15.8;
        r->flesch = 206.835 - 84.6 * sy / w - 1.015 * w / n;
    }

    ph_free(ph);
    free(ph);
    free(a.w);
    free(a.pool);
    free(a.s);

    drop_rules_off(r, o->off);

    return r;
}
