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
 * wwb.h - the Writing Aids (stage 1 of the Writer's Workbench).
 *
 * The analysis reads the text of a document and makes a report: the counts
 * and the readability grades, the wordy and misused phrases, the long
 * sentences, the sentences that open with an expletive, the estimated
 * passives and the doubled words.  It never changes the document.  The
 * report is a document of its own (wwb_report_doc); each finding is a line of
 * the form "Pos 1234  Sect 1.2.3  text" that Go To uses (wwb_locate).
 * docs/WRITING-AIDS.txt says what is built and why.
 */
#ifndef WWB_H
#define WWB_H

#include <stddef.h>
#include "msdoc.h"

/* The sentence length (in words) above which a sentence is long. */
#define WWB_LONG_WORDS 40

/*
 * The most findings of one kind that a report lists.  The lists of the
 * result hold every finding, so that the markers in the text can mark them
 * all.
 */
#define WWB_LIST_MAX 200

/* What the report holds. */
enum {
    WWB_FULL, /* the summary and the three lists */
    WWB_GRADES, /* the summary only */
    WWB_PHRASES,
    WWB_SENTENCES,
    WWB_DOUBLED,
    WWB_KINDS
};

/* The flags of a built-in phrase: the kind in the low two bits. */
#define WWB_PHRASE 0
#define WWB_NOTE 1 /* a usage note: a word of one entry, off by default */
#define WWB_EXCEPTION 2 /* a place where a shorter entry does not match */
#define WWB_KIND_MASK 3
#define WWB_ENDS 4 /* the phrase matches the end of a word */

typedef struct {
    const char *phrase; /* lower case words divided by one space */
    const char *advice;
    int flags;
} WwbPhrase;

extern const WwbPhrase wwb_phrases[];
extern const int wwb_nphrases;

/*
 * The text that the analysis reads.  Each paragraph is the text of one column
 * of a block (a cell of a table is a paragraph); a headline is marked and is
 * not read as a sentence.  Every character of the text has the number that
 * Go To takes as its position: the characters of the whole document are
 * counted from 1 in the order of the blocks and the columns, and the
 * characters that are not part of the range still count.
 */
typedef struct {
    int start; /* the offset of the first byte in buf */
    int len;
    int item; /* the item of the block, or -1 */
    int col;
    int headline;
    int sect; /* the index in sects, or -1 */
} WwbPara;

typedef struct {
    char *buf; /* the bytes of all the paragraphs, each ending in a NUL */
    int n;
    long *pos; /* the position of each byte of buf (0 for a NUL) */
    unsigned char *key; /* 1 for a byte of the legend of a keycap */
    WwbPara *para;
    int npara;
    int cappara;
    char **sects; /* the section numbers: 1.2.3, or - */
    int nsects;
    int cap;
} WwbText;

/* The text of the items lo to hi (inclusive) of a document. */
WwbText *
wwb_text_from_doc(const Doc *d, int lo, int hi);

/*
 * The text of a string, for the tests: a newline ends a paragraph, a line
 * that begins with "# " is a headline, and the characters are numbered from
 * 1.
 */
WwbText *
wwb_text_from_string(const char *s);

void
wwb_text_free(WwbText *t);

/* The settings of one analysis. */
typedef struct {
    int long_words; /* the sentences above this many words are long */
    int notes; /* the usage notes are on */
    const char *user; /* the text of the user phrase file, or NULL */
    unsigned off; /* bit WWB_K_x set: that rule is off (Setup, W145) */
} WwbOptions;

/* The kinds of finding (the list that a finding is in). */
enum {
    WWB_K_LONG,
    WWB_K_EXPLETIVE,
    WWB_K_PASSIVE,
    WWB_K_DOUBLED,
    WWB_K_PHRASE,
    WWB_K_COUNT
};

/*
 * A finding: where it is, and the text that the report shows.  pos is the
 * number of its first character and end the number of its last one (the end
 * of the sentence, the word or the phrase), where a marker is put.
 */
typedef struct {
    long pos;
    long end;
    int kind;
    char *sect; /* the section number of the finding */
    int words; /* the length of a sentence, or 0 */
    char *text;
} WwbFinding;

typedef struct {
    WwbFinding *v;
    int n;
    int cap;
} WwbList;

typedef struct {
    int paragraphs;
    int sentences;
    int words;
    int letters;
    int syllables;
    int nominalizations;
    int longest; /* the words of the longest sentence */
    long longest_pos;
    char *longest_sect;
    int shortest;
    long shortest_pos;
    char *shortest_sect;
    int short_sentences; /* fewer than 14 words */
    int long_sentences; /* more than the limit */
    int expletives;
    int passives;
    int phrases; /* the findings of the phrase list */
    int notes_found; /* the usage notes found (counted when they are off) */
    int doubled;
    int long_words; /* the limit that was used */
    int notes_on;
    unsigned off; /* bit WWB_K_x set: that rule was off, nothing was found */
    double kincaid;
    double ari;
    double coleman;
    double flesch;
    WwbList phrase_list;
    WwbList long_list;
    WwbList expletive_list;
    WwbList passive_list;
    WwbList doubled_list;
} WwbResult;

WwbResult *
wwb_analyse(const WwbText *t, const WwbOptions *o);

/* The bit of a kind of finding in the field off of the options and results. */
#define WWB_KIND_BIT(kind) (1u << (kind))

void
wwb_result_free(WwbResult *r);

/*
 * Every sentence of the text, in order, for the tests and the audit: fn is
 * called with the position of the first character, the section number, the
 * number of words, the number of the paragraph and the words divided by one
 * space.
 */
typedef void (*WwbSentenceFn)(void *ctx, long pos, const char *sect,
                              int words, int para, const char *text);

void
wwb_sentences(const WwbText *t, WwbSentenceFn fn, void *ctx);

/* The syllables of a word (the letters of it; digits count as one). */
int
wwb_syllables(const char *word);

/*
 * The text of the report, one line for each block: a line of the kind 1 is a
 * headline.  what is one of WWB_FULL to WWB_DOUBLED.  scope says what was
 * read (for the first lines), lang is the language of the dictionary
 * setting or NULL.
 */
typedef struct {
    int headline;
    char *s;
} WwbLine;

typedef struct {
    WwbLine *v;
    int n;
    int cap;
} WwbLines;

void
wwb_report(const WwbResult *r, int what, const char *scope, const char *lang,
           WwbLines *out);

void
wwb_lines_free(WwbLines *l);

/* Adds a line to the lines (a headline when headline is 1). */
void
wwb_lines_add(WwbLines *l, int headline, const char *s);

/* The report as a new unnamed document: a section for each headline. */
Doc *
wwb_report_doc(const WwbLines *l);

/*
 * The position of a character as the report names it: the item, the column
 * and the token of the character number pos of the document, or -1 when
 * there is no such character.
 */
int
wwb_locate(const Doc *d, long pos, int *item, int *col, int *tok);

/* The number after "Pos " in a line of the report, or -1. */
long
wwb_line_pos(const char *line);

#endif
