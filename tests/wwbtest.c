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
 * wwbtest.c - the unit tests of the Writing Aids (src/wwb.c, wwbrep.c): the
 * counts, the grades, the syllables, each class of finding, the user phrase
 * file, the text that is read from a document, the positions and the report.
 * Every expected number is worked out by hand in the comment above its check.
 *
 *     wwbtest                the tests
 *     wwbtest --report FILE  print the full report of a document
 */
#include "../src/util.h"
#include "../src/editor.h"
#include "../src/wwb.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int fails = 0;
static int checks = 0;

#define CHECK(c, ...)                                                          \
    do {                                                                       \
        checks++;                                                              \
        if (!(c)) {                                                            \
            printf("FAIL line %d: ", __LINE__);                                \
            printf(__VA_ARGS__);                                               \
            printf("\n");                                                      \
            fails++;                                                           \
        }                                                                      \
    } while (0)


static int
near(double a, double b)
{
    return fabs(a - b) < 0.006;
}


/* The analysis of a string with the usual options. */
static WwbResult *
an(const char *text, const char *user)
{
    WwbOptions o;
    WwbText *t = wwb_text_from_string(text);
    WwbResult *r;

    memset(&o, 0, sizeof o);
    o.long_words = WWB_LONG_WORDS;
    o.user = user;
    r = wwb_analyse(t, &o);
    wwb_text_free(t);

    return r;
}


static int
has(const WwbList *l, const char *needle)
{
    for (int i = 0; i < l->n; i++) {
        if (strstr(l->v[i].text, needle) != NULL) {
            return 1;
        }
    }

    return 0;
}


/* ----------------------------------------------------------- rules off */
/* The analysis of a string with a long limit of 5 words and rules off. */
static WwbResult *
an_off(const char *text, unsigned off)
{
    WwbOptions o;
    WwbText *t = wwb_text_from_string(text);
    WwbResult *r;

    memset(&o, 0, sizeof o);
    o.long_words = 5;
    o.off = off;
    r = wwb_analyse(t, &o);
    wwb_text_free(t);

    return r;
}


static int
count_of(const WwbResult *r, int kind)
{
    switch (kind) {
    case WWB_K_LONG:
        return r->long_sentences;
    case WWB_K_EXPLETIVE:
        return r->expletives;
    case WWB_K_PASSIVE:
        return r->passives;
    case WWB_K_DOUBLED:
        return r->doubled;
    case WWB_K_PHRASE:
        return r->phrases;
    default:
        return -1;
    }
}


static const WwbList *
list_of(const WwbResult *r, int kind)
{
    const WwbList *lists[WWB_K_COUNT] = {&r->long_list, &r->expletive_list,
                                         &r->passive_list, &r->doubled_list,
                                         &r->phrase_list};

    return lists[kind];
}


/* A rule that is off finds nothing and the other rules find what they did. */
static void
test_rules_off(void)
{
    const char *text = "There is a dog in the park today. The ball was "
                       "thrown by the boy to the girl. We went in order to "
                       "see the the sea.";
    WwbResult *all = an_off(text, 0);

    for (int k = 0; k < WWB_K_COUNT; k++) {
        CHECK(count_of(all, k) > 0, "kind %d has no finding to turn off", k);
        CHECK(list_of(all, k)->n == count_of(all, k),
              "kind %d: list %d, count %d", k, list_of(all, k)->n,
              count_of(all, k));
    }

    CHECK(all->off == 0, "off of the usual analysis is %u", all->off);

    for (int off = 0; off < WWB_K_COUNT; off++) {
        WwbResult *r = an_off(text, WWB_KIND_BIT(off));

        CHECK(r->off == WWB_KIND_BIT(off), "off %u", r->off);

        for (int k = 0; k < WWB_K_COUNT; k++) {
            if (k == off) {
                CHECK(count_of(r, k) == 0 && list_of(r, k)->n == 0,
                      "rule %d is off: count %d, list %d", k,
                      count_of(r, k), list_of(r, k)->n);
            } else {
                CHECK(count_of(r, k) == count_of(all, k) &&
                      list_of(r, k)->n == list_of(all, k)->n,
                      "rule %d is on and must not change: %d, %d", k,
                      count_of(r, k), list_of(r, k)->n);
            }
        }

        CHECK(r->words == all->words && r->sentences == all->sentences &&
              near(r->flesch, all->flesch),
              "the counts of words and the grades do not change");
        wwb_result_free(r);
    }

    /* Every rule off: no finding of any kind, and the report says off. */
    WwbResult *none = an_off(text, (1u << WWB_K_COUNT) - 1u);
    WwbLines lines;
    int off_lines = 0;

    for (int k = 0; k < WWB_K_COUNT; k++) {
        CHECK(count_of(none, k) == 0, "kind %d found %d", k,
              count_of(none, k));
    }

    wwb_report(none, WWB_FULL, "the test", "en_US", &lines);

    for (int i = 0; i < lines.n; i++) {
        if (strstr(lines.v[i].s, "off (Setup, Writing Aids)") != NULL) {
            off_lines++;
        }
    }

    CHECK(off_lines >= 7, "the report has %d lines that say off", off_lines);
    wwb_lines_free(&lines);

    /* A rule that is on does not say off. */
    wwb_report(all, WWB_FULL, "the test", "en_US", &lines);

    for (int i = 0; i < lines.n; i++) {
        CHECK(strstr(lines.v[i].s, "off (Setup, Writing Aids)") == NULL,
              "a rule that is on says off: %s", lines.v[i].s);
    }

    wwb_lines_free(&lines);
    wwb_result_free(none);
    wwb_result_free(all);
}


/* ---------------------------------------------------------------- counts */
static void
test_counts(void)
{
    /*
     * Three sentences of three words: 9 words; letters 3+3+3, 3+3+3, 1+4+4 =
     * 27; every word has one syllable: 9.  Kincaid = 11.8*9/9 + 0.39*9/3 -
     * 15.59 = -2.62.  ARI = 4.71*27/9 + 0.5*9/3 - 21.43 = -5.80.  Coleman-
     * Liau = 5.88*27/9 - 29.5*3/9 - 15.8 = -7.99.  Flesch = 206.835 -
     * 84.6*9/9 - 1.015*9/3 = 119.19.
     */
    WwbResult *r = an("The cat sat. The dog ran. A bird flew.", NULL);

    CHECK(r->sentences == 3, "sentences %d", r->sentences);
    CHECK(r->words == 9, "words %d", r->words);
    CHECK(r->letters == 27, "letters %d", r->letters);
    CHECK(r->syllables == 9, "syllables %d", r->syllables);
    CHECK(r->paragraphs == 1, "paragraphs %d", r->paragraphs);
    CHECK(near(r->kincaid, -2.62), "kincaid %f", r->kincaid);
    CHECK(near(r->ari, -5.80), "ari %f", r->ari);
    CHECK(near(r->coleman, -7.99), "coleman %f", r->coleman);
    CHECK(near(r->flesch, 119.19), "flesch %f", r->flesch);
    wwb_result_free(r);

    /*
     * Abbreviations and numbers.  "Dr. Smith went to Washington." is one
     * sentence of 5 words.  "He met Mr. Jones at 3.14 p.m. on Fig. 2." is
     * one sentence of 10 words (He, met, Mr, Jones, at, 3.14, p.m, on, Fig,
     * 2): the dots of Mr., 3.14, p.m. and Fig. end nothing, the dot after 2
     * is followed by a capital.  "They talked." has 2 words: 3 sentences,
     * 17 words.
     */
    r = an("Dr. Smith went to Washington. He met Mr. Jones at 3.14 p.m. on "
           "Fig. 2. They talked.", NULL);
    CHECK(r->sentences == 3, "abbreviations: sentences %d", r->sentences);
    CHECK(r->words == 17, "abbreviations: words %d", r->words);
    wwb_result_free(r);

    /*
     * A full stop that stands alone, as it does after a marker that is not
     * text (a reference to a section): "It is shown in . Then it ends here ."
     * is two sentences of 4 and 4 words, not one of 8.  The same holds for
     * a question mark that stands alone.
     */
    r = an("It is shown in . Then it ends here .", NULL);
    CHECK(r->sentences == 2 && r->words == 8, "lone full stop: %d sentences "
          "%d words", r->sentences, r->words);
    wwb_result_free(r);
    r = an("Is it shown in ? Then it ends here .", NULL);
    CHECK(r->sentences == 2 && r->words == 8, "lone question mark: %d "
          "sentences %d words", r->sentences, r->words);
    wwb_result_free(r);
    r = an("It is shown in . and then it goes on here.", NULL);
    CHECK(r->sentences == 1 && r->words == 10, "lone full stop before a lower "
          "case word: %d sentences %d words", r->sentences, r->words);
    wwb_result_free(r);

    /*
     * Quotes.  He said "Go home." | Then he left. | "Why?" she asked.  The
     * dot inside the closing quote ends the first sentence (the next word is
     * a capital), the second ends before a quote; "Why?" is followed by a
     * lower case word, so it goes on: 3 sentences of 4, 3 and 3 words.
     */
    r = an("He said \"Go home.\" Then he left. \"Why?\" she asked.", NULL);
    CHECK(r->sentences == 3, "quotes: sentences %d", r->sentences);
    CHECK(r->words == 10, "quotes: words %d", r->words);
    wwb_result_free(r);

    /*
     * Hyphens and apostrophes.  Well-known, cats, don't, run, they, walk: 6
     * words (the two hyphens cut run--they); letters 9+4+4+3+4+4 = 28;
     * syllables well 1 + known 1, cats 1, dont 1, run 1, they 1, walk 1 = 7.
     */
    r = an("Well-known cats don't run--they walk.", NULL);
    CHECK(r->words == 6, "hyphens: words %d", r->words);
    CHECK(r->letters == 28, "hyphens: letters %d", r->letters);
    CHECK(r->syllables == 7, "hyphens: syllables %d", r->syllables);
    wwb_result_free(r);

    /*
     * Longest and shortest.  "I ran. " is 7 characters, so the second
     * sentence begins at 8 and has 9 words; it has 45 characters with its
     * dot, then a space, so the third begins at 54.
     */
    r = an("I ran. The quick brown fox jumped over the lazy dog. Go.", NULL);
    CHECK(r->longest == 9 && r->longest_pos == 8, "longest %d at %ld",
          r->longest, r->longest_pos);
    CHECK(r->shortest == 1 && r->shortest_pos == 54, "shortest %d at %ld",
          r->shortest, r->shortest_pos);
    CHECK(r->short_sentences == 3, "short sentences %d", r->short_sentences);
    wwb_result_free(r);

    /* Numbers alone are no sentence: the table of figures has none. */
    r = an("The count is 42.\n\n42\n\n1999", NULL);
    CHECK(r->sentences == 1 && r->words == 4, "numbers: %d sentences %d words",
          r->sentences, r->words);
    wwb_result_free(r);

    /* A headline is no sentence and no word. */
    r = an("# Intro\nOne short line here.", NULL);
    CHECK(r->sentences == 1 && r->words == 4, "headline: %d sentences %d "
          "words", r->sentences, r->words);
    wwb_result_free(r);

    /* A line end without a full stop does not end the sentence. */
    r = an("We saw the tree\nand the house. We left.", NULL);
    CHECK(r->sentences == 2 && r->words == 9, "line end: %d sentences %d "
          "words", r->sentences, r->words);
    wwb_result_free(r);
}


/* ------------------------------------------------------------- syllables */
static void
test_syllables(void)
{
    static const struct {
        const char *w;
        int n;
    } t[] = {
        /* One vowel group each. */
        {"the", 1}, {"cat", 1}, {"walk", 1}, {"strength", 1}, {"they", 1},
        {"boys", 1}, {"through", 1},
        /* The silent e, es and ed. */
        {"make", 1}, {"makes", 1}, {"wanted", 2}, {"jumped", 1}, {"used", 1},
        {"passes", 2}, {"called", 1}, {"handled", 2},
        /* The e of le is a syllable. */
        {"table", 2}, {"simple", 2}, {"syllable", 3},
        /* Two vowels in two syllables. */
        {"media", 3}, {"actual", 3}, {"radio", 3}, {"serious", 3},
        {"social", 2}, {"nation", 2}, {"language", 2}, {"quality", 3},
        {"organism", 4},
        /* y as a vowel and as a consonant. */
        {"happy", 2}, {"layout", 2}, {"player", 2}, {"yes", 1}, {"eye", 1},
        /* The table of exceptions. */
        {"every", 2}, {"business", 2}, {"create", 2}, {"created", 3},
        {"quiet", 2}, {"science", 2}, {"people", 2}, {"being", 2},
        {"somewhere", 2}, {"idea", 3},
        /* Longer words and sums of parts. */
        {"readability", 5}, {"document", 3}, {"sentence", 2},
        {"well-known", 2}, {"HTML", 1}, {"1999", 1}, {"Don't", 1},
        {"Readability", 5}};

    for (size_t i = 0; i < sizeof t / sizeof t[0]; i++) {
        int n = wwb_syllables(t[i].w);

        CHECK(n == t[i].n, "syllables of %s: %d, expected %d", t[i].w, n,
              t[i].n);
    }
}


/* -------------------------------------------------------------- findings */
static void
test_findings(void)
{
    /* Phrases of the built-in list: in order to -> to; a lot of -> many. */
    WwbResult *r = an("In order to win, we need a lot of luck.", NULL);

    CHECK(r->phrases == 2, "phrases %d", r->phrases);
    CHECK(has(&r->phrase_list, "[In order to] win we need ... -> to"),
          "the phrase in order to with its advice");
    CHECK(has(&r->phrase_list, "[a lot of] luck -> Often obsolete"),
          "the phrase a lot of with its advice");
    CHECK(r->phrase_list.n == 2 && r->phrase_list.v[0].pos == 1,
          "the position of the first phrase is %ld",
          r->phrase_list.n > 0 ? r->phrase_list.v[0].pos : -1L);

    wwb_result_free(r);

    /* A longer phrase wins over a shorter one that begins in the same word. */
    r = an("We left due to the fact that it rained.", NULL);
    CHECK(r->phrases == 1 && has(&r->phrase_list, "-> because"),
          "due to the fact that: %d", r->phrases);
    wwb_result_free(r);

    /* The user phrase file: a phrase with a replacement and one without. */
    r = an("The purple monkey ate a banana split.",
           "# my list\npurple monkey | pm\nbanana split\n");
    CHECK(r->phrases == 2, "user phrases %d", r->phrases);
    CHECK(has(&r->phrase_list, "-> pm"), "the user replacement");
    CHECK(has(&r->phrase_list, "-> A phrase of your own list."),
          "the user phrase without a replacement");
    wwb_result_free(r);

    /* A line !phrase dismisses a phrase of the built-in list. */
    r = an("In order to win, we need a lot of luck.", "!A Lot Of\n");
    CHECK(r->phrases == 1 && !has(&r->phrase_list, "[a lot of]"),
          "the dismissed phrase: %d", r->phrases);
    wwb_result_free(r);

    /* The same line dismisses a phrase of the user list. */
    r = an("The purple monkey ate.", "purple monkey|pm\n!purple monkey\n");
    CHECK(r->phrases == 0, "a dismissed user phrase: %d", r->phrases);
    wwb_result_free(r);

    /* A usage note (a single word) is off until the line +notes. */
    r = an("It was actually fine.", NULL);
    CHECK(r->phrases == 0 && r->notes_found == 1, "notes off: %d phrases, %d "
          "notes", r->phrases, r->notes_found);
    wwb_result_free(r);
    r = an("It was actually fine.", "+notes\n");
    CHECK(r->phrases == 1 && r->notes_on == 1 && has(&r->phrase_list,
          "[actually]"), "notes on: %d phrases", r->phrases);
    wwb_result_free(r);

    /* An exception (about which) keeps the note of which from matching. */
    r = an("The topic about which we spoke was long.", "+notes\n");
    CHECK(r->phrases == 0, "the exception about which: %d", r->phrases);
    wwb_result_free(r);
    r = an("The topic which we spoke of was long.", "+notes\n");
    CHECK(r->phrases == 1, "which without the exception: %d", r->phrases);
    wwb_result_free(r);

    /* A long sentence: 45 words are long, 40 are not. */
    char big[2000];
    size_t o = 0;

    for (int i = 0; i < 45; i++) {
        o += usz(snprintf(big + o, sizeof big - o, "alpha%d ", i));
    }

    big[o - 1] = '.';
    big[o] = '\0';
    r = an(big, NULL);
    CHECK(r->long_sentences == 1 && r->long_list.v[0].words == 45,
          "long sentences %d", r->long_sentences);
    wwb_result_free(r);
    o = 0;

    for (int i = 0; i < 40; i++) {
        o += usz(snprintf(big + o, sizeof big - o, "alpha%d ", i));
    }

    big[o - 1] = '.';
    big[o] = '\0';
    r = an(big, NULL);
    CHECK(r->long_sentences == 0, "40 words are not long: %d",
          r->long_sentences);
    wwb_result_free(r);

    /* Expletive openers. */
    r = an("There are many reasons. It is clear that the plan works. It "
           "rained. There it is. It is the committee who decides.", NULL);
    CHECK(r->expletives == 3, "expletives %d", r->expletives);
    wwb_result_free(r);

    /* Passives: was written (irregular), were made, is related (ed). */
    r = an("The report was written by the committee. The cats sat down. The "
           "tools were not made well. The facts are related. We saw a bed.",
           NULL);
    CHECK(r->passives == 3, "passives %d", r->passives);
    CHECK(has(&r->passive_list, "[was written]"), "the form of the passive");
    CHECK(has(&r->passive_list, "[were not made]"), "an adverb is inside the "
          "brackets: the form is up to the participle");
    wwb_result_free(r);

    /* Doubled words: in a sentence, at a line end; that that and had had are
       no defect. */
    r = an("This is the the best. We saw the\nthe tree. Hello.\nHello again. "
           "He knew that that was so. He had had enough.", NULL);
    CHECK(r->doubled == 2, "doubled %d", r->doubled);
    CHECK(has(&r->doubled_list, "[the the]"), "the doubled pair");
    wwb_result_free(r);

    /* Nominalizations: administration, improvement, flexibility. */
    r = an("The administration needs improvement and flexibility.", NULL);
    CHECK(r->nominalizations == 3, "nominalizations %d", r->nominalizations);
    wwb_result_free(r);
}


/* ------------------------------------------------------------- documents */
static void
put_text(Block *b, int col, const char *s)
{
    Text *t = &b->cols[col].text;

    text_delete(t, 0, t->n);

    for (; *s != '\0'; s++) {
        text_insert(t, t->n, tok_char(u8(*s)));
    }

    Tok nl;

    memset(&nl, 0, sizeof nl);
    nl.kind = TK_NL;
    text_insert(t, t->n, nl);
}


static Doc *
make_doc(void)
{
    /*
     * Items: 0 Section, 1 Plus, 2 Section, 3 headline "Intro", 4 text, 5
     * Section, 6 headline "Next", 7 text, 8 a table of two columns, 9 Minus.
     */
    Doc *d = doc_new(1);

    put_text(d->items[3].blk, 0, "Intro");

    Block *b4 = block_new(1);

    put_text(b4, 0, "In order to win we need luck.");
    doc_insert_item(d, 4, IT_BLOCK, b4);
    doc_insert_item(d, 5, IT_SECT, NULL);

    Block *b6 = block_new(1);

    put_text(b6, 0, "Next");
    doc_insert_item(d, 6, IT_BLOCK, b6);

    Block *b7 = block_new(1);

    put_text(b7, 0, "There is a lot of work.");
    doc_insert_item(d, 7, IT_BLOCK, b7);

    Block *b8 = block_new(2);

    put_text(b8, 0, "Red apples.");
    put_text(b8, 1, "Green pears.");
    doc_insert_item(d, 8, IT_BLOCK, b8);

    return d;
}


static void
test_document(void)
{
    Doc *d = make_doc();
    size_t l0 = 0;
    uint8_t *before = doc_serialize(d, &l0);
    WwbText *t = wwb_text_from_doc(d, 0, d->nitems - 1);
    WwbOptions o;

    memset(&o, 0, sizeof o);
    o.long_words = WWB_LONG_WORDS;

    /* Paragraphs: Intro and Next are headlines; five others are text. */
    int heads = 0;

    for (int i = 0; i < t->npara; i++) {
        heads += t->para[i].headline;
    }

    CHECK(heads == 2 && t->npara == 6, "paragraphs %d headlines %d", t->npara,
          heads);

    /* The section numbers are those of the Editor (sect_number). */
    for (int i = 0; i < t->npara; i++) {
        char num[64];

        sect_number(d, t->para[i].item, num, sizeof num);
        CHECK(strcmp(num, t->sects[t->para[i].sect]) == 0,
              "the section of item %d: %s, the Editor gives %s",
              t->para[i].item, t->sects[t->para[i].sect], num);
    }

    WwbResult *r = wwb_analyse(t, &o);

    /*
     * Text: "In order to win we need luck." 7 words, "There is a lot of
     * work." 6, the cells "Red apples." 2 and "Green pears." 2: 4 sentences,
     * 17 words.  The headlines are not counted.
     */
    CHECK(r->sentences == 4 && r->words == 17, "document: %d sentences %d "
          "words", r->sentences, r->words);
    CHECK(r->phrases == 3 && r->expletives == 1, "document: %d phrases %d "
          "expletives", r->phrases, r->expletives);

    /*
     * Positions.  The characters of the document are counted from 1 over all
     * the blocks and the columns: "Intro" 1-5, then "In order..." from 6.
     * The phrase in order to begins at 6; "There is a lot of work." begins at
     * 6 + 29 + 4 ("Next") = 39: the phrase there is begins there and the
     * phrase a lot of at 39 + 9 = 48.
     */
    CHECK(r->phrase_list.n == 3 && r->phrase_list.v[0].pos == 6 &&
          r->phrase_list.v[1].pos == 39 && r->phrase_list.v[2].pos == 48,
          "positions %ld, %ld and %ld",
          r->phrase_list.n > 0 ? r->phrase_list.v[0].pos : -1L,
          r->phrase_list.n > 1 ? r->phrase_list.v[1].pos : -1L,
          r->phrase_list.n > 2 ? r->phrase_list.v[2].pos : -1L);
    CHECK(strcmp(r->phrase_list.v[0].sect, "1") == 0 &&
          strcmp(r->phrase_list.v[1].sect, "2") == 0, "sections %s and %s",
          r->phrase_list.v[0].sect, r->phrase_list.v[1].sect);

    /* wwb_locate gives the character of the position. */
    for (int i = 0; i < r->phrase_list.n; i++) {
        int item = -1;
        int col = -1;
        int tok = -1;
        int rc = wwb_locate(d, r->phrase_list.v[i].pos, &item, &col, &tok);

        CHECK(rc == 0 && item == (i == 0 ? 4 : 7) && col == 0 &&
              tok == (i == 2 ? 9 : 0), "locate %ld: %d %d %d %d",
              r->phrase_list.v[i].pos, rc, item, col, tok);
    }

    CHECK(wwb_locate(d, 0, &(int) {0}, &(int) {0}, &(int) {0}) == -1,
          "position 0 is no character");
    CHECK(wwb_locate(d, 100000, &(int) {0}, &(int) {0}, &(int) {0}) == -1,
          "a position past the end");

    /* A range: only the block of item 7 is read, and the numbers stay. */
    WwbText *t2 = wwb_text_from_doc(d, 7, 7);
    WwbResult *r2 = wwb_analyse(t2, &o);

    CHECK(r2->sentences == 1 && r2->words == 6 && r2->phrases == 2 &&
          r2->phrase_list.v[1].pos == 48 &&
          strcmp(r2->phrase_list.v[1].sect, "2") == 0,
          "a range: %d sentences, %d words, position %ld section %s",
          r2->sentences, r2->words,
          r2->phrase_list.n > 1 ? r2->phrase_list.v[1].pos : -1L,
          r2->phrase_list.n > 1 ? r2->phrase_list.v[1].sect : "?");
    wwb_result_free(r2);
    wwb_text_free(t2);

    wwb_result_free(r);
    wwb_text_free(t);

    /* The analysis reads and changes nothing: the bytes are the same. */
    size_t l1 = 0;
    uint8_t *after = doc_serialize(d, &l1);

    CHECK(before != NULL && after != NULL && l0 == l1 &&
          memcmp(before, after, l0) == 0, "the bytes of the document differ "
          "after the analysis");
    free(after);
    free(before);
    doc_free(d);

    /* A marker is no text: a note between two words adds none. */
    d = doc_new(0);

    Block *b = d->items[1].blk;

    put_text(b, 0, "Fact. More.");
    text_insert(&b->cols[0].text, 5, tok_marker(1, bytes("x"), 1));

    WwbText *t3 = wwb_text_from_doc(d, 0, d->nitems - 1);
    WwbResult *r3 = wwb_analyse(t3, &o);

    CHECK(r3->words == 2 && r3->sentences == 2, "marker: %d words %d "
          "sentences", r3->words, r3->sentences);
    wwb_result_free(r3);
    wwb_text_free(t3);
    doc_free(d);
}


/* ---------------------------------------------------------------- report */
static int
line_with(const WwbLines *l, const char *needle)
{
    for (int i = 0; i < l->n; i++) {
        if (strstr(l->v[i].s, needle) != NULL) {
            return 1;
        }
    }

    return 0;
}


static void
test_report(void)
{
    Doc *d = make_doc();
    WwbText *t = wwb_text_from_doc(d, 0, d->nitems - 1);
    WwbOptions o;
    WwbLines l;

    memset(&o, 0, sizeof o);
    o.long_words = WWB_LONG_WORDS;

    WwbResult *r = wwb_analyse(t, &o);

    wwb_report(r, WWB_FULL, "the whole document", "en_US", &l);
    CHECK(l.n > 10 && l.v[0].headline == 1 && strcmp(l.v[0].s, "Summary") == 0,
          "the report begins with Summary");
    CHECK(line_with(&l, "Kincaid grade") && line_with(&l, "= 11.8*S/W + "
                                                          "0.39*W/N - 15.59"),
          "the Kincaid formula is printed");
    CHECK(line_with(&l, "Automated Readability Index") &&
          line_with(&l, "4.71*L/W + 0.5*W/N - 21.43") &&
          line_with(&l, "5.88*L/W - 29.5*N/W - 15.8") &&
          line_with(&l, "206.835 - 84.6*S/W - 1.015*W/N"), "the formulas");
    CHECK(line_with(&l, "ESTIMATE"), "the word ESTIMATE");

    int heads = 0;
    int finds = 0;

    for (int i = 0; i < l.n; i++) {
        heads += l.v[i].headline;

        long p = wwb_line_pos(l.v[i].s);

        if (p >= 0) {
            finds++;
            CHECK(strstr(l.v[i].s, "  Sect ") != NULL, "a finding names its "
                  "section: %s", l.v[i].s);
        }
    }

    CHECK(heads == 4, "four sections: %d", heads);
    CHECK(finds >= 4, "findings with a position: %d", finds);
    CHECK(wwb_line_pos("Pos 1234  Sect 1.2  text") == 1234, "Pos 1234");
    CHECK(wwb_line_pos("Position 1") == -1, "not a Pos line");
    CHECK(wwb_line_pos("Pos x") == -1, "Pos without a number");

    /* The document of the report: a section for each headline. */
    Doc *rd = wwb_report_doc(&l);
    int sects = 0;

    for (int i = 0; i < rd->nitems; i++) {
        sects += rd->items[i].type == IT_SECT;
    }

    CHECK(rd->structured == 1 && sects == heads + 1 && rd->modified == 0,
          "the report document: %d sections, modified %d", sects,
          rd->modified);

    /* The headline is a block of its own, the lines of a section one block. */
    const Text *ht = &rd->items[3].blk->cols[0].text;

    CHECK(ht->n == 8 && ht->v[0].a == 'S' && ht->v[7].kind == TK_NL,
          "the headline block holds Summary and a line end: %d tokens",
          ht->n);
    CHECK(rd->items[4].type == IT_BLOCK && rd->items[5].type == IT_SECT,
          "the lines of Summary are one block: item 4 type %d, item 5 type "
          "%d", rd->items[4].type, rd->items[5].type);

    char num[64];

    sect_number(rd, 3, num, sizeof num);
    CHECK(strcmp(num, "1") == 0, "the first section of the report: %s", num);
    doc_free(rd);
    wwb_lines_free(&l);

    /* The other kinds hold one section each. */
    static const int kinds[] = {WWB_GRADES, WWB_PHRASES, WWB_SENTENCES,
                                WWB_DOUBLED};
    static const char *const names[] = {"Summary", "Phrases", "Sentences",
                                        "Doubled words"};

    for (int k = 0; k < 4; k++) {
        wwb_report(r, kinds[k], "the highlighted blocks", "de_DE", &l);
        CHECK(l.n > 1 && l.v[0].headline == 1 &&
              strcmp(l.v[0].s, names[k]) == 0, "the report %d begins with %s",
              k, names[k]);
        CHECK(line_with(&l, "Analysed: the highlighted blocks."),
              "the scope of report %d", k);
        CHECK(line_with(&l, "the dictionary language is de_DE"),
              "the language note of report %d", k);

        int h = 0;

        for (int i = 0; i < l.n; i++) {
            h += l.v[i].headline;
        }

        CHECK(h == 1, "report %d has one section: %d", k, h);
        wwb_lines_free(&l);
    }

    wwb_result_free(r);
    wwb_text_free(t);

    /* An empty text. */
    r = an("", NULL);
    wwb_report(r, WWB_FULL, "the whole document", NULL, &l);
    CHECK(line_with(&l, "There is no text to analyse."), "the empty report");
    wwb_lines_free(&l);
    wwb_result_free(r);
    doc_free(d);
}


/* ---------------------------------------------------------------- audit */
/* The sentences of a text, as the audit lists them. */
typedef struct {
    int n;
    int words[64];
    long pos[64];
} SentList;


static void
sent_collect(void *ctx, long pos, const char *sect, int words, int para,
             const char *text)
{
    SentList *l = ctx;

    (void) sect;
    (void) para;
    (void) text;

    if (l->n < 64) {
        l->words[l->n] = words;
        l->pos[l->n] = pos;
    }

    l->n++;
}


/* The number of sentences of a text; the words of the first are in *w0. */
static int
sentences_of(const char *text, int *w0)
{
    SentList l;
    WwbText *t = wwb_text_from_string(text);

    memset(&l, 0, sizeof l);
    wwb_sentences(t, sent_collect, &l);
    wwb_text_free(t);

    if (w0 != NULL) {
        *w0 = l.n > 0 ? l.words[0] : 0;
    }

    return l.n;
}


/* A column of a block with a keycap between two texts. */
static void
put_keys(Block *b, const char *before, const char *legend, const char *after)
{
    Text *t = &b->cols[0].text;
    uint8_t data[64];
    size_t n = 0;

    text_delete(t, 0, t->n);

    for (; *before != '\0'; before++) {
        text_insert(t, t->n, tok_char(u8(*before)));
    }

    data[n++] = '1';

    for (; *legend != '\0'; legend++) {
        data[n++] = u8(*legend);
    }

    data[n++] = 0;
    data[n++] = '\r';
    data[n++] = '\n';
    text_insert(t, t->n, tok_marker(37, data, n));

    for (; *after != '\0'; after++) {
        text_insert(t, t->n, tok_char(u8(*after)));
    }

    Tok nl;

    memset(&nl, 0, sizeof nl);
    nl.kind = TK_NL;
    text_insert(t, t->n, nl);
}


/* The audit of the sentences (task 65): what ends a sentence and what not. */
static void
test_audit(void)
{
    int w;

    /* A mark that a comma, a colon or a semicolon follows does not end. */
    CHECK(sentences_of("Copies, Print Double Sided?, Sort Output Pages? and "
                       "the page range are refused.", &w) == 1 && w == 13,
          "a question mark and a comma do not end a sentence");
    CHECK(sentences_of("The letters A, B, ..., Z, AA and AB follow.", &w) == 1,
          "an ellipsis and a comma do not end a sentence");
    CHECK(sentences_of("Preview cannot start ...: REASON is shown.", &w) == 1,
          "an ellipsis and a colon do not end a sentence");
    CHECK(sentences_of("The text \"The file is bad.\", \"Cannot open\" is "
                       "shown.", &w) == 1,
          "a full stop in a quote and a comma do not end a sentence");
    CHECK(sentences_of("The box reads \"Save it?\"; Yes saves it.", &w) == 1,
          "a question mark in a quote and a semicolon do not end a sentence");
    CHECK(sentences_of("Is it done?\" Yes, it is.", &w) == 2 && w == 3,
          "a question mark and a closing quote end a sentence");

    /* The full stop of an abbreviation follows the word at once. */
    CHECK(sentences_of("The names are (DATE, TIME, REV). In the other mode "
                       "nothing is shown.", &w) == 2 && w == 6,
          "REV). is the end of a sentence, not the abbreviation Rev.");
    CHECK(sentences_of("Name: [C]. Diamond and Hidden as usual.", &w) == 2,
          "[C]. is the end of a sentence, not an initial");
    CHECK(sentences_of("The two characters ^M. It is no line end.", &w) == 2,
          "^M. is the end of a sentence, not an initial");
    CHECK(sentences_of("The title is \"NAME - page N/M - Z%\". The pictures "
                       "are made with it.", &w) == 2,
          "the stop after Z and a quote ends a sentence, not an initial");
    CHECK(sentences_of("J. Smith went home. He sat.", &w) == 2 && w == 4,
          "an initial still does not end a sentence");
    CHECK(sentences_of("Mr. Smith (Dr. Jones) went home. He sat.", &w) == 2,
          "an abbreviation still does not end a sentence");

    /* A sign alone is no end of a sentence in a list of signs. */
    CHECK(sentences_of("The signs ! , ; : . ' | @ are ordinary.", &w) == 1,
          "a full stop alone before a quote does not end a sentence");

    /* A line end ends the paragraph unless the next line continues it. */
    CHECK(sentences_of("Item one\nItem two\nItem three", &w) == 3 && w == 2,
          "the lines of a list are sentences of their own");
    CHECK(sentences_of("a sentence that\ncontinues here.", &w) == 1 && w == 5,
          "a sentence goes on when the next line begins in lower case");
    CHECK(sentences_of("It ends here.\nnext line goes on", &w) == 2,
          "a line that ends a sentence ends it before a lower case line");
    CHECK(sentences_of("The text goes on\n\nand a new paragraph", &w) == 2,
          "an empty line ends the paragraph");

    /* A keycap is read as the words of its legend. */
    Doc *d = doc_new(1);
    Block *b = block_new(1);
    Block *b2 = block_new(1);
    Block *b3 = block_new(1);

    put_keys(b, "Press ", "Ctrl-H", " to set it.");
    doc_insert_item(d, 4, IT_BLOCK, b);
    put_keys(b2, "", "F6", " (also Ctrl-E) opens the editor.");
    doc_insert_item(d, 5, IT_BLOCK, b2);
    put_keys(b3, "", "F1", "");
    doc_insert_item(d, 6, IT_BLOCK, b3);

    WwbText *t = wwb_text_from_doc(d, 0, d->nitems - 1);
    SentList l;

    memset(&l, 0, sizeof l);
    wwb_sentences(t, sent_collect, &l);
    CHECK(l.n == 2 && l.words[0] == 5 && l.words[1] == 6,
          "keycaps: %d sentences, %d and %d words", l.n, l.words[0],
          l.words[1]);
    CHECK(l.n == 2 && l.pos[0] == 1 && l.pos[1] == 18,
          "the positions %ld and %ld", l.pos[0], l.pos[1]);

    /* The place of a sentence that begins with a keycap is the keycap. */
    int item = -1;
    int col = -1;
    int tok = -1;

    CHECK(wwb_locate(d, l.pos[1], &item, &col, &tok) == 0 && item == 5 &&
          tok == 0 && tok_mtype(&d->items[item].blk->cols[0].text.v[tok]) == 37,
          "the place of a sentence that begins with a keycap: %d %d", item,
          tok);
    wwb_text_free(t);
    doc_free(d);
}



/* The number of findings of one kind in a string, by the usual options. */
static int
found(const char *text, int kind)
{
    WwbResult *r = an(text, NULL);
    int n = 0;

    switch (kind) {
    case WWB_K_LONG:
        n = r->long_sentences;
        break;
    case WWB_K_EXPLETIVE:
        n = r->expletives;
        break;
    case WWB_K_PASSIVE:
        n = r->passives;
        break;
    case WWB_K_DOUBLED:
        n = r->doubled;
        break;
    default:
        n = r->phrases;
        break;
    }

    wwb_result_free(r);

    return n;
}


/*
 * The rules that misjudged the real text of the manuals (W129, task 71): a
 * doubled word of two statements, of a keycap, of a name and a placeholder or
 * of a quoted example; the phrases that are a count, a field or a verb; the
 * "There is no" of a message; the term and the definition of a hanging label;
 * a participle that names a state.
 */
static void
test_rules(void)
{
    /* A doubled word of running text is found, also at a sentence start. */
    CHECK(found("This is the the best.", WWB_K_DOUBLED) == 1,
          "a doubled word of running text");
    CHECK(found("The the tree is old.", WWB_K_DOUBLED) == 1,
          "a doubled word that begins the sentence has a capital");

    /* A comma, a colon or a quote between the words makes two statements. */
    CHECK(found("Lib Copy: copy to the library.", WWB_K_DOUBLED) == 0,
          "a colon between the words");
    CHECK(found("Ends the line: an end-of-line is put in, in the block.",
                WWB_K_DOUBLED) == 0, "a comma between the words");
    CHECK(found("Use the keys, and and or are words.", WWB_K_DOUBLED) == 1,
          "a pair after a comma is a pair");
    CHECK(found("Say \"the the\" to test it.", WWB_K_DOUBLED) == 0,
          "a quoted example is on purpose");
    CHECK(found("A printer Printer field.", WWB_K_DOUBLED) == 0,
          "a name and a field name differ in case");
    CHECK(found("Set the value No NO now.", WWB_K_DOUBLED) == 0,
          "a value and a placeholder");
    CHECK(found("The counter format letters are i I and a A.",
                WWB_K_DOUBLED) == 0, "letters of one character");
    CHECK(found("Go to page PAGE or PAGE PAGE here.", WWB_K_DOUBLED) == 0,
          "a placeholder in capitals");
    CHECK(found("Press P P to set it.", WWB_K_DOUBLED) == 0,
          "a pair of one letter");
    CHECK(found("Read the list: list items follow.", WWB_K_DOUBLED) == 0,
          "a colon between two words of the same case");

    /* The legend of a keycap is a word of the text, but not a doubled one. */
    Doc *d = doc_new(1);
    Block *b = block_new(1);

    put_keys(b, "Press ", "Alt", " Alt works as it should.");
    doc_insert_item(d, 4, IT_BLOCK, b);

    WwbText *t = wwb_text_from_doc(d, 0, d->nitems - 1);
    WwbOptions o;

    memset(&o, 0, sizeof o);
    o.long_words = WWB_LONG_WORDS;

    WwbResult *r = wwb_analyse(t, &o);

    CHECK(r->doubled == 0 && r->sentences == 1,
          "a keycap beside the same word: %d doubled, %d sentences",
          r->doubled, r->sentences);
    wwb_result_free(r);
    wwb_text_free(t);
    doc_free(d);

    /* A count, a field and a verb are no wordy phrase. */
    CHECK(found("The number of the section is printed.", WWB_K_PHRASE) == 0,
          "number of is a count");
    CHECK(found("A number of cases are open.", WWB_K_PHRASE) == 1,
          "a number of is wordy");
    CHECK(found("It changes the kind of an open document.", WWB_K_PHRASE) == 0,
          "the kind of a document");
    CHECK(found("It was kind of like a brother.", WWB_K_PHRASE) == 1,
          "kind of like is a hedge");
    CHECK(found("The author of the document is kept.", WWB_K_PHRASE) == 0,
          "the author is a field");
    CHECK(found("We make a new first level section.", WWB_K_PHRASE) == 0,
          "make a is a verb");
    CHECK(found("They make an adjustment in the margin.", WWB_K_PHRASE) == 1,
          "make an adjustment in is still wordy");

    /* There is no ... denies that something exists: no phrase, no opener. */
    CHECK(found("There is no current section.", WWB_K_PHRASE) == 0 &&
          found("There is no current section.", WWB_K_EXPLETIVE) == 0,
          "a message that denies");
    CHECK(found("There is nothing to undo.", WWB_K_EXPLETIVE) == 0 &&
          found("There are no files.", WWB_K_EXPLETIVE) == 0 &&
          found("There are no files.", WWB_K_PHRASE) == 0,
          "nothing and no files");
    CHECK(found("There is a problem with the model.", WWB_K_EXPLETIVE) == 1,
          "an expletive that asserts");
    CHECK(found("There are two ways to make it.", WWB_K_EXPLETIVE) == 1,
          "an expletive with a number");
    CHECK(found("The change helps where there is one.", WWB_K_PHRASE) == 1,
          "there is one in a sentence is still a dead phrase");
    CHECK(found("There is no doubt that it works.", WWB_K_PHRASE) == 1,
          "the longer entry stands over the exception");

    /* A participle that names a state is no passive. */
    CHECK(found("A document is unstructured or structured.",
                WWB_K_PASSIVE) == 0, "unstructured and structured");
    CHECK(found("The file is unchanged and the name is unused.",
                WWB_K_PASSIVE) == 0, "an un word");
    CHECK(found("The document is structured.", WWB_K_PASSIVE) == 0,
          "structured names a state");
    CHECK(found("The file was saved by the Editor.", WWB_K_PASSIVE) == 1,
          "a passive is still found");

    /* The term and the definition of a hanging label are two sentences. */
    char def[600];
    size_t n = 0;

    for (int i = 0; i < 40; i++) {
        n += usz(snprintf(def + n, sizeof def - n, "word%d ", i));
    }

    def[n - 1] = '.';
    def[n] = '\0';

    d = doc_new(1);
    b = block_new(1);

    Text *tx = &b->cols[0].text;
    Tok ctl;

    memset(&ctl, 0, sizeof ctl);
    ctl.kind = TK_CTRL;
    ctl.a = 0x1A;
    text_delete(tx, 0, tx->n);

    for (const char *s = "Hyphenation list"; *s != '\0'; s++) {
        text_insert(tx, tx->n, tok_char(u8(*s)));
    }

    text_insert(tx, tx->n, ctl);

    for (const char *s = def; *s != '\0'; s++) {
        text_insert(tx, tx->n, tok_char(u8(*s)));
    }

    doc_insert_item(d, 4, IT_BLOCK, b);
    t = wwb_text_from_doc(d, 0, d->nitems - 1);
    r = wwb_analyse(t, &o);
    CHECK(r->sentences == 2 && r->long_sentences == 0,
          "a hanging label and its text: %d sentences, %d long", r->sentences,
          r->long_sentences);
    wwb_result_free(r);
    wwb_text_free(t);
    doc_free(d);

    /* A tab after text separates two cells; before text it is an indent. */
    CHECK(found("\tThe indent is no cell and the sentence goes on and on.",
                WWB_K_DOUBLED) == 0 && sentences_of("\tAn indent only.", NULL)
          == 1, "a leading tab is an indent");
    CHECK(sentences_of("Term\tThe definition of the term.", NULL) == 2,
          "a tab after text separates two cells");
}


/* The report of a document file, as text. */
static int
report_file(const char *path)
{
    char err[200];
    Doc *d = doc_load(path, err, sizeof err);
    WwbOptions o;
    WwbLines l;

    if (d == NULL) {
        printf("%s\n", err);

        return 1;
    }

    memset(&o, 0, sizeof o);
    o.long_words = WWB_LONG_WORDS;

    WwbText *t = wwb_text_from_doc(d, 0, d->nitems - 1);
    WwbResult *r = wwb_analyse(t, &o);

    wwb_report(r, WWB_FULL, "the whole document", "en_US", &l);

    for (int i = 0; i < l.n; i++) {
        printf("%s%s\n", l.v[i].headline != 0 ? "# " : "", l.v[i].s);
    }

    wwb_lines_free(&l);
    wwb_result_free(r);
    wwb_text_free(t);
    doc_free(d);

    return 0;
}


/* One line of the audit: the data of a sentence and the text at its Pos. */
typedef struct {
    const Doc *d;
} Audit;


static void
audit_sentence(void *ctx, long pos, const char *sect, int words, int para,
               const char *text)
{
    const Audit *au = ctx;
    int item;
    int col;
    int tok;
    char at[24];
    int n = 0;

    at[0] = '\0';

    if (wwb_locate(au->d, pos, &item, &col, &tok) == 0) {
        const Text *tx = &au->d->items[item].blk->cols[col].text;

        if (tx->v[tok].kind == TK_MARKER) {
            at[n++] = '#';
        }

        for (int k = tok; k < tx->n && n < 20; k++) {
            if (tx->v[k].kind == TK_CHAR) {
                at[n++] = (char) tx->v[k].a;
            }
        }
    }

    at[n] = '\0';
    printf("S\t%ld\t%s\t%d\t%d\t%s\t%s\n", pos, sect, words, para, at, text);
}


/* The sentences of a document, one per line, and the totals. */
static int
sentences_file(const char *path)
{
    char err[200];
    Doc *d = doc_load(path, err, sizeof err);
    WwbOptions o;
    Audit au;

    if (d == NULL) {
        printf("%s\n", err);

        return 1;
    }

    memset(&o, 0, sizeof o);
    o.long_words = WWB_LONG_WORDS;
    au.d = d;

    WwbText *t = wwb_text_from_doc(d, 0, d->nitems - 1);
    WwbResult *r = wwb_analyse(t, &o);

    printf("T\t%d\t%d\t%d\t%d\n", r->paragraphs, r->sentences, r->words,
           r->long_sentences);
    wwb_sentences(t, audit_sentence, &au);
    wwb_result_free(r);
    wwb_text_free(t);
    doc_free(d);

    return 0;
}


int
main(int argc, char **argv)
{
    if (argc == 3 && strcmp(argv[1], "--sentences") == 0) {
        return sentences_file(argv[2]);
    }

    if (argc == 3 && strcmp(argv[1], "--report") == 0) {
        return report_file(argv[2]);
    }

    test_counts();
    test_rules_off();
    test_syllables();
    test_findings();
    test_document();
    test_report();
    test_audit();
    test_rules();
    printf("wwbtest: %d checks, %d failures\n", checks, fails);

    return fails != 0;
}
