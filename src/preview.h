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
 * preview.h - F12, Print, Preview through LaTeX and the DVI viewer.
 *
 * The part of the document that the caller names is written to a private
 * temporary directory, strprint makes a DVI file of it with latex while a
 * panel shows the progress, and the viewer dviview shows the file.  All the
 * files are deleted afterwards, on every error and when the program is
 * stopped.  See docs/PRINT-LATEX.txt.
 */
#ifndef PREVIEW_H
#define PREVIEW_H
#include "editor.h"
#include "pvcore.h"

/*
 * Preview part (a part of the document of the editor, made with the
 * doc_part functions).  The result is told in the message line of e.
 * error_log is 0 to leave the Error Log out of the pages.  The faults of the
 * run become Print Error markers of the document (perr.h); when faults is not
 * NULL they are put there instead, with the items of the document, and
 * nothing is marked (the Document Manager's Preview has no document to
 * mark).
 */
void
preview_run(Editor *e, Doc *part, int error_log, DiagList *faults);


/*
 * 1 makes the next Previews wait until the viewer ends, without a control
 * socket (the preview mode of the Editor, stred --preview); 0 is the
 * default, the viewer stays open (docs/PREVIEW-OPEN.txt).
 */
void
preview_set_wait(int on);


/*
 * Called after each key of the Editor: reaps the viewers that the Editor
 * started and tells the viewer of the pages of this document, once, that the
 * document was changed after them (docs/PREVIEW-OPEN.txt).  It does nothing
 * while no viewer is known.
 */
void
preview_note_edit(Editor *e);


/*
 * The Editor ends: the viewers that it opened end with it (W150).  Each one
 * is asked to end (request QUIT), then given SIGTERM and at last SIGKILL, and
 * the automatic run that is going is stopped.  It is called at every end of
 * the Editor and does nothing when no viewer is known.
 */
void
preview_end_all(void);


/*
 * The same for a signal that ends the Editor (term_on_fatal): safe to call
 * in a signal handler.
 */
void
preview_signal_end(void);


/* The kinds of part that a viewer can follow (preview_set_auto). */
enum {
    PA_NONE,
    PA_DOCUMENT,
    PA_BLOCK,
    PA_SECTION
};


/*
 * Tells how the next explicit Preview makes its part, so that the viewer
 * that shows it can be made current again by itself (docs/AUTO-PREVIEW.txt):
 * the kind, the identity (Block.sid) of the block or of the headline of the
 * section, the choices of the panel for a document, and the error log
 * choice.  PA_NONE clears it.
 */
void
preview_set_auto(int kind, unsigned sid, int title, const char *from,
                 const char *to, int error_log);


/* 1 turns the automatic Preview on (the setting), 0 off; the environment
   variable STRATA_NO_AUTOPREVIEW turns it off whatever the setting is. */
void
preview_auto_enable(int on);


/* Notes that a key or a mouse event arrived: the idle time starts again. */
void
preview_auto_input(void);


/*
 * Called by the event loop when it has waited without an event: follows the
 * runs that go and starts the run of a viewer that is out of date and has
 * waited long enough.  It never waits.
 */
void
preview_auto_poll(Editor *e);


/*
 * The milliseconds that the event loop may wait for a key before the next
 * call of preview_auto_poll, or -1 when nothing is to be done.
 */
int
preview_auto_wait_ms(Editor *e);


/* Stops the runs that go in the background (the end of the Editor). */
void
preview_auto_stop(void);


/*
 * Names the kind of part and the fields of the panel of the next preview
 * (for example "document title=1 from=2 to=3"); the text is part of the
 * fingerprint of the preview cache (pvcache.h).
 */
void
preview_set_key(const char *key);


/*
 * 0 leaves the PRINT FAILED banner out of the pages of the next previews
 * (the marks stay); 1 puts it in (the default).
 */
void
preview_set_banner(int on);


/*
 * The text of the watermark of the next preview ("" for none).  It is given
 * to the Printer as --watermark and it is part of the fingerprint of the
 * pages, so that another text is not served from the cache.
 */
void
preview_set_watermark(const char *text);

/*
 * The darkness of the watermark of the next preview in percent of black (0
 * to 100).  It is given to the Printer as --watermark-darkness when the
 * watermark has a text.  The caller puts it in the key of the panel for the
 * fingerprint.
 */
void
preview_set_watermark_darkness(int percent);


/*
 * Draw the wait panel of a run of strprint: the title of the box, the
 * stage (the third stage, after LaTeX, is called last), the page, the gauge
 * and the line of hints (NULL for "Esc cancels").  Print uses it too.
 */
void
preview_panel(const char *title, const char *last, const PvProg *p,
              const char *extra);


/* The directory of the document, or "." for a document with no name. */
void
preview_docdir(const Editor *e, char *out, size_t cap);
#endif
