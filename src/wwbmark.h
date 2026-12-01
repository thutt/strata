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
 * wwbmark.h - the findings of the Writing Aids as markers in the text.
 *
 * A finding is a Comment marker (type 6) of the kind Writing Aids: its name
 * (record 1) is "Writing Aids", record 2 is the time of the run, and the
 * nested text holds the finding in plain words.  Three records say what the
 * lower pane shows: 3 the kind (wwb- and the name of the rule), 4 the rule, 5
 * the measure and 6 the advice.  Any other reader of the Comment marker keeps
 * the records that it does not know, and a Print or a Preview leaves the
 * marker out as it leaves out every comment.  docs/WWB-MARKERS.txt has the
 * design.
 */
#ifndef WWBMARK_H
#define WWBMARK_H

#include "editor.h"
#include "wwb.h"

/* The name of the author of a finding marker. */
#define WWBM_AUTHOR "Writing Aids"

/* 1 when the token is a Comment marker of the kind Writing Aids. */
int
wwbm_is(const Tok *k);


/*
 * The three parts of a finding: the rule, the measure and the advice (each
 * is left empty when the marker has none).
 */
void
wwbm_parts(const Tok *k, char *rule, size_t rcap, char *measure, size_t mcap,
           char *advice, size_t acap);


/* How many finding markers the document holds. */
int
wwbm_count(const Doc *d);


/*
 * Replaces the finding markers of the document by those of the result r (a
 * run of the analysis of the items lo to hi): every old marker is removed
 * first, whatever its place, and the comments of people are never touched.
 * One marker is put at the end of each finding that the lists of r hold, with
 * no limit; *unmarked is the number of findings in a place that cannot hold
 * a marker.  Returns the number of markers inserted.  The text of the document is not changed.
 */
int
wwbm_apply(Editor *e, const WwbResult *r, int long_words, int *unmarked);


/* Removes all the finding markers; returns how many. */
int
wwbm_remove_all(Editor *e);


/*
 * One kind of finding that the document holds as markers: id is the name of
 * the kind in the record 3 of the marker (without the prefix wwb-), label
 * is a short name for a list, and count is the number of markers of the
 * kind.
 */
typedef struct {
    const char *id;
    const char *label;
    int count;
} WwbmKind;


/*
 * Fills out (room for cap entries) with the kinds of finding that the
 * document holds, one entry for each kind that has at least one marker, in
 * the order of the rules of the Writing Aids.  Returns the number of
 * entries.  The strings are those of the program and stay valid.
 */
int
wwbm_kind_counts(const Doc *d, WwbmKind *out, int cap);


/*
 * Removes the finding markers of the kind with this id (as wwbm_kind_counts
 * gives it) and no other marker; returns how many, or 0 when the id is not
 * known or the document holds none of the kind.
 */
int
wwbm_remove_kind(Editor *e, const char *id);


/* Removes the finding marker under the cursor; returns 1, or 0 for none. */
int
wwbm_remove_here(Editor *e);


/*
 * The next (forward is 1) or the previous token of the kind that is(k) says,
 * from the place from, in the order of the document, wrapping at the end:
 * *wrapped is 1 when it wrapped.  Returns 1 and the place, or 0 when the
 * document has none.  This is the function that the keys for the next and
 * the previous comment will use (W109).
 */
int
wwbm_find_kind(const Doc *d, const Pos *from, int forward,
               int (*is)(const Tok *k), Pos *out, int *wrapped);


/*
 * Moves the cursor to the next or the previous Comment marker, whether a
 * person or the Writing Aids made it, in the order of the text; the search
 * wraps at the end of the document and a message reports the wrap.  A folded
 * section that holds the comment is opened.  Returns 1 when the cursor moved.
 */
int
wwbm_find_comment(Editor *e, int forward);


/* Moves the cursor to the next or the previous finding marker. */
int
wwbm_find(Editor *e, int forward);


/*
 * The text of the lower pane for the marker k: the lines of a report with
 * the rule as the headline, then the measure, the advice and a hint.
 */
void
wwbm_pane_lines(const Tok *k, WwbLines *out);

#endif
