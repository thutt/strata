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

/* term_x11.c - X11 backend for term.h (plain Xlib, core fonts; no toolkit).
 *
 * A window holds a grid of character cells drawn with a monospaced Unicode
 * ("iso10646-1") core font, so the CP437 box-drawing characters used by the
 * screens of the program render natively.  The editor and the master menu
 * are unchanged: they only see the cell-buffer API in term.h.
 *
 * Environment (all optional):
 *   STRATA_X11_FONT   full XLFD of the normal font (the bold font is derived by
 *                replacing "medium" with "bold")
 *   STRATA_X11_XFT    fontconfig family for the anti-aliased (Xft) path, e.g.
 *   "Liberation Mono";
 *                "0" forces the core-font path (default family: DejaVu Sans
 *                Mono)
 *   STRATA_X11_SIZE   Xft: pixel size of the font (default 16).  Core fonts: 13
 *   | 15 | 18 | 20 (default 15)
 *   STRATA_X11_GEOM   COLSxROWS           (default 80x50); the columns stay
 *                fixed and the user may change the rows
 *   STRATA_X11_DUMP   file; the text of the screen is written there after each
 *                redraw (used by the automated tests)
 */
#include "util.h"
#include "term.h"
#include "termbuf.h"
#include "layout.h"
#include "config.h"
#include "color.h"
#include "log.h"
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/keysym.h>
#include <X11/Xatom.h>
#ifdef HAVE_XFT
#include <X11/Xft/Xft.h>
#endif
#include <limits.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/select.h>
#include <unistd.h>
#include <sys/time.h>

static Display *dpy;
static Window win;
static GC gc;
/*
 * Everything is drawn into this off-screen picture and then copied to the
 * window, so that the window never shows a half-drawn screen.  An exposed
 * window is repaired by copying, without drawing anything again.
 */
static Pixmap pm;
static int dirty_x0 = INT_MAX;
static int dirty_y0 = INT_MAX;
static int dirty_x1 = -1;
static int dirty_y1 = -1;
static XFontStruct *fnt[2]; /* normal, bold */
/* cell width, height, font ascent */
static int cw;
static int chh;
/* The least number of rows: the tallest boxes of the Editor need 20. */
#define MIN_ROWS 20

static int fixed_cols;
static int max_rows;

/*
 * The size of the window in pixels, as the last ConfigureNotify gave it.  It
 * is larger than the picture when a window manager gives a height that is not
 * a whole number of lines (a tiling window manager ignores the size hints), or
 * when the number of lines is limited.
 */
static int win_pw;
static int win_ph;

/*
 * The height that the user chose is kept in the settings once it has not
 * changed for a second, and at the end of the run at the latest.  The rows
 * that are in the file, or that the window had at the start, are saved_rows.
 */
#define SAVE_DELAY_MS 1000
static int saved_rows;
static int geometry_forced; /* STRATA_X11_GEOM is set: nothing is kept */
static int pending_rows; /* 0: nothing waits to be saved */
static struct timeval pending_since;
static int asc;
static Atom wm_delete;

/*
 * The colors that were asked of the server: the color 0xRRGGBB, its pixel
 * and, for the Xft fonts, its XftColor.  There are never more than a few
 * dozen in use (the colors of the kinds of text, and the swatches of the
 * Colors panel); when the table is full the oldest entry is replaced.
 */
#define COLOR_CACHE 512
static struct {
    unsigned rgb;
    unsigned long pixel;
#ifdef HAVE_XFT
    XftColor xft;
#endif
} ccache[COLOR_CACHE];
static int ncached;
static int cache_next;

/* The colors in use when the picture was last drawn: see term_present. */
static unsigned drawn_generation;

/* where the cursor was last drawn */
static int pcx = -1;
static int pcy = -1;
static int pvis;
static int mapped;
#ifdef HAVE_XFT
static int use_xft;
/* normal, bold, italic, bold italic */
static XftFont *xf[4];
/* fallback for glyphs the mono font lacks */
static XftFont *xf_fb;
/* the small A of the name LaTeX: seven tenths of the size of the text */
static XftFont *xf_small;
static XftDraw *xd;
#endif


/* The entry of the table for the color rgb: it is asked of the server once. */
static int
color_entry(unsigned rgb)
{
    int scr = DefaultScreen(dpy);

    for (int i = 0; i < ncached; i++) {
        if (ccache[i].rgb == rgb) {
            return i;
        }
    }

    int i = ncached;

    if (ncached < COLOR_CACHE) {
        ncached++;
    } else {
        i = cache_next;
        cache_next = (cache_next + 1) % COLOR_CACHE;
    }

    XColor c;

    memset(&c, 0, sizeof c);
    c.red = u16(((rgb >> 16) & 0xFF) * 257);
    c.green = u16(((rgb >> 8) & 0xFF) * 257);
    c.blue = u16((rgb & 0xFF) * 257);
    c.flags = DoRed | DoGreen | DoBlue;
    ccache[i].rgb = rgb;

    if (XAllocColor(dpy, DefaultColormap(dpy, scr), &c) != 0) {
        ccache[i].pixel = c.pixel;
    } else {
        ccache[i].pixel = (rgb & 0x808080) != 0 ? WhitePixel(dpy, scr) :
                                                  BlackPixel(dpy, scr);
    }
#ifdef HAVE_XFT
    XRenderColor xr;

    xr.red = c.red;
    xr.green = c.green;
    xr.blue = c.blue;
    xr.alpha = 0xFFFF;

    if (use_xft != 0) {
        XftColorAllocValue(dpy, DefaultVisual(dpy, scr),
                           DefaultColormap(dpy, scr), &xr, &ccache[i].xft);
    }
#endif

    return i;
}


static unsigned long
pixel_of(unsigned rgb)
{
    return ccache[color_entry(rgb)].pixel;
}


#ifdef HAVE_XFT
static XftColor *
xft_of(unsigned rgb)
{
    return &ccache[color_entry(rgb)].xft;
}
#endif


/* The background color of normal text, which is also the page color. */
static unsigned
normal_bg(void)
{
    return color_active()->pair[CK_NORMAL].bg;
}


static XFontStruct *
load_font(const char *xlfd)
{
    return XLoadQueryFont(dpy, xlfd);
}

#ifdef HAVE_XFT
static int
open_xft(void)
{
    const char *fam = getenv("STRATA_X11_XFT");

    if (fam != NULL && strcmp(fam, "0") == 0) {
        return -1;
    }

    if (fam == NULL || *fam == '\0' || strcmp(fam, "1") == 0) {
        fam = "DejaVu Sans Mono";
    }

    int size = getenv("STRATA_X11_SIZE") != NULL ?
                   atoi(getenv("STRATA_X11_SIZE")) :
                   16;

    if (size < 8) {
        size = 16;
    }

    static const char *style[4] = {"", ":bold", ":italic", ":bold:italic"};
    char name[200];

    for (int i = 0; i < 4; i++) {
        snprintf(name, sizeof name, "%s:pixelsize=%d%s", fam, size, style[i]);
        xf[i] = XftFontOpenName(dpy, DefaultScreen(dpy), name);
    }

    if (xf[0] == NULL) {
        return -1;
    }

    XGlyphInfo gi;

    XftTextExtents8(dpy, xf[0], bytes("M"), 1, &gi);
    cw = gi.xOff;
    asc = xf[0]->ascent;
    chh = xf[0]->ascent + xf[0]->descent;

    if (cw < 4 || chh < 6) {
        return -1;
    }

    /* a style with different metrics would break the grid */
    for (int i = 1; i < 4; i++) {
        if (xf[i] != NULL) {
            XftTextExtents8(dpy, xf[i], bytes("M"), 1, &gi);

            if (gi.xOff != cw) {
                XftFontClose(dpy, xf[i]);
                xf[i] = NULL;
            }
        }
    }

    snprintf(name, sizeof name, "DejaVu Sans:pixelsize=%d", size);
    xf_fb = XftFontOpenName(dpy, DefaultScreen(dpy), name);
    snprintf(name, sizeof name, "%s:pixelsize=%d", fam,
             size * 7 / 10 < 5 ? 5 : size * 7 / 10);
    xf_small = XftFontOpenName(dpy, DefaultScreen(dpy), name);
    use_xft = 1;

    return 0;
}
#endif


static int
open_fonts(void)
{
#ifdef HAVE_XFT
    if (open_xft() == 0) {
        return 0;
    }
#endif

    const char *env = getenv("STRATA_X11_FONT");
    char normal[256];
    char bold[256];

    if (env != NULL && *env != '\0') {
        snprintf(normal, sizeof normal, "%s", env);
        snprintf(bold, sizeof bold, "%s", env);
        char *p = strstr(bold, "medium");

        if (p != NULL) {
            memcpy(p, "bold\0\0", 6);
            memmove(p + 4, p + 6, strlen(p + 6) + 1);
        }
    } else {
        int size = getenv("STRATA_X11_SIZE") != NULL ?
                       atoi(getenv("STRATA_X11_SIZE")) :
                       15;
        const char *dims;

        switch (size) {
            case 13:
                dims = "13-120-75-75-c-80";
                break;

            case 18:
                dims = "18-120-100-100-c-90";
                break;

            case 20:
                dims = "20-200-75-75-c-100";
                break;

            default:
                dims = "15-140-75-75-c-90";
                break;
        }

        snprintf(normal, sizeof normal,
                 "-misc-fixed-medium-r-normal--%s-iso10646-1", dims);
        snprintf(bold, sizeof bold, "-misc-fixed-bold-r-normal--%s-iso10646-1",
                 dims);
    }

    fnt[0] = load_font(normal);

    if (fnt[0] == NULL) {
        fnt[0] = load_font(
            "-misc-fixed-medium-r-normal--15-140-75-75-c-90-iso10646-1");
    }

    if (fnt[0] == NULL) {
        fnt[0] = load_font("fixed");
    }

    if (fnt[0] == NULL) {
        return -1;
    }

    fnt[1] = load_font(bold);

    if (fnt[1] == NULL ||
        fnt[1]->max_bounds.width != fnt[0]->max_bounds.width) {
        fnt[1] = fnt[0];
    }

    cw = fnt[0]->max_bounds.width;
    asc = fnt[0]->ascent;
    chh = fnt[0]->ascent + fnt[0]->descent;

    return 0;
}


/* The part of the picture that has changed since it was last copied. */
static void
mark_dirty(int x, int y, int w, int h)
{
    if (x < dirty_x0) {
        dirty_x0 = x;
    }

    if (y < dirty_y0) {
        dirty_y0 = y;
    }

    if (x + w > dirty_x1) {
        dirty_x1 = x + w;
    }

    if (y + h > dirty_y1) {
        dirty_y1 = y + h;
    }
}


/*
 * Paint the strips of the window that the picture does not cover with the
 * ground.  The window is never cleared by the server, so a strip keeps what
 * was drawn there before the window was made smaller (a part of a line).
 */
static void
paint_margin(void)
{
    int pw = tb_C * cw;
    int ph = tb_R * chh;

    XSetForeground(dpy, gc, pixel_of(normal_bg()));

    if (win_pw > pw) {
        XFillRectangle(dpy, win, gc, pw, 0, uns(win_pw - pw), uns(win_ph));
    }

    if (win_ph > ph) {
        XFillRectangle(dpy, win, gc, 0, ph, uns(pw), uns(win_ph - ph));
    }
}


/* Copy the whole picture to the window. */
static void
copy_all(void)
{
    XCopyArea(dpy, pm, win, gc, 0, 0, uns(tb_C * cw), uns(tb_R * chh), 0, 0);
    paint_margin();
}


/* (Re)create the picture at the size of the screen, filled with the ground. */
static void
make_picture(void)
{
    int scr = DefaultScreen(dpy);

    if (pm != 0) {
        XFreePixmap(dpy, pm);
    }

    pm = XCreatePixmap(dpy, win, uns(tb_C * cw), uns(tb_R * chh),
                       uns(DefaultDepth(dpy, scr)));
    XSetForeground(dpy, gc, pixel_of(normal_bg()));
    XFillRectangle(dpy, pm, gc, 0, 0, uns(tb_C * cw), uns(tb_R * chh));
#ifdef HAVE_XFT
    if (use_xft != 0 && xd != NULL) {
        XftDrawChange(xd, pm);
    }
#endif
    dirty_x0 = INT_MAX;
    dirty_y0 = INT_MAX;
    dirty_x1 = -1;
    dirty_y1 = -1;
}


int
term_open(void)
{
    dpy = XOpenDisplay(NULL);

    if (dpy == NULL) {
        return -1;
    }

    if (open_fonts() != 0) {
        XCloseDisplay(dpy);
        dpy = NULL;
        return -1;
    }

    /* 80x50: like an old SVGA text mode */
    int scr = DefaultScreen(dpy);
    int cols = 80;
    int rows = 50;
    const char *g = getenv("STRATA_X11_GEOM");

    if (g != NULL) {
        sscanf(g, "%dx%d", &cols, &rows);
        geometry_forced = 1;
    } else {
        /* The height that the user kept: at most the rows of the screen. */
        Config cfg;
        int screen_rows = DisplayHeight(dpy, scr) / chh;

        config_load(&cfg);

        if (cfg.x11_rows != 0) {
            rows = config_clamp_rows(cfg.x11_rows, screen_rows);
        }
    }

    saved_rows = rows;

    if (cols < 20) {
        cols = 20;
    }

    if (rows < MIN_ROWS) {
        rows = MIN_ROWS;
    }

    tb_resize(rows, cols);
    color_init(1);
    drawn_generation = color_generation();
    win_pw = cols * cw;
    win_ph = rows * chh;
    win = XCreateSimpleWindow(dpy, RootWindow(dpy, scr), 0, 0, uns(cols * cw),
                              uns(rows * chh), 0,
                              pixel_of(color_active()->pair[CK_NORMAL].fg),
                              pixel_of(normal_bg()));
    XSelectInput(dpy, win, KeyPressMask | KeyReleaseMask | ButtonPressMask |
                 ExposureMask | StructureNotifyMask | FocusChangeMask);
    wm_delete = XInternAtom(dpy, "WM_DELETE_WINDOW", False);
    XSetWMProtocols(dpy, win, &wm_delete, 1);
    XSizeHints sh;

    memset(&sh, 0, sizeof sh);
    sh.base_width = 0;
    sh.base_height = 0;

    /*
     * The width is fixed.  The height may be changed in whole rows, from 20
     * rows to as many as the screen holds.
     */
    fixed_cols = cols;
    max_rows = DisplayHeight(dpy, scr) / chh;

    if (max_rows < rows) {
        max_rows = rows;
    }

    sh.flags = PResizeInc | PMinSize | PMaxSize | PBaseSize;
    sh.width_inc = cw;
    sh.height_inc = chh;
    sh.min_width = cols * cw;
    sh.max_width = cols * cw;
    sh.min_height = MIN_ROWS * chh;
    sh.max_height = max_rows * chh;

    XSetWMNormalHints(dpy, win, &sh);
    char cls_name[] = "stred";
    char cls_class[] = "Strata";
    XClassHint ch = {cls_name, cls_class};

    XSetClassHint(dpy, win, &ch);
    XStoreName(dpy, win, "Strata");
    gc = XCreateGC(dpy, win, 0, NULL);
    XSetGraphicsExposures(dpy, gc, False);
    /* The window is never cleared by the server; the picture is copied. */
    XSetWindowBackgroundPixmap(dpy, win, None);
    make_picture();
#ifdef HAVE_XFT
    if (use_xft != 0) {
        xd = XftDrawCreate(dpy, pm, DefaultVisual(dpy, scr),
                           DefaultColormap(dpy, scr));
    }
#endif

    XMapWindow(dpy, win);

    for (;;) {
        XEvent e;

        XNextEvent(dpy, &e);

        if (e.type == MapNotify) {
            break;
        }

        if (e.type == Expose) {
            break;
        }
    }

    mapped = 1;

    return 0;
}


/* Milliseconds from the start of the wait to now. */
static long
waited_ms(void)
{
    struct timeval now;

    gettimeofday(&now, NULL);

    return (now.tv_sec - pending_since.tv_sec) * 1000L +
           (now.tv_usec - pending_since.tv_usec) / 1000L;
}


/* Keeps the rows in the settings.  A failure is logged and is no error. */
static void
save_rows(void)
{
    char err[200];
    int rows = pending_rows;

    pending_rows = 0;

    if (rows == 0 || rows == saved_rows || geometry_forced != 0) {
        return;
    }

    if (config_set_rows(1, rows, max_rows, err, sizeof err) != 0) {
        log_warn("term_x11: the height of the window, %d rows, was not "
                 "kept in the settings: %s", rows, err);

        return;
    }

    saved_rows = rows;
}


/* Saves the height when it has not changed for a while. */
static void
save_rows_settled(void)
{
    if (pending_rows != 0 && waited_ms() >= SAVE_DELAY_MS) {
        save_rows();
    }
}


void
term_close(void)
{
    if (dpy == NULL) {
        return;
    }

    save_rows();
#ifdef HAVE_XFT
    if (use_xft != 0) {
        XftDrawDestroy(xd);

        for (int i = 0; i < 4; i++) {
            if (xf[i] != NULL) {
                XftFontClose(dpy, xf[i]);
            }
        }

        if (xf_fb != NULL) {
            XftFontClose(dpy, xf_fb);
        }

        if (xf_small != NULL) {
            XftFontClose(dpy, xf_small);
        }

        memset(xf, 0, sizeof xf);
        xf_fb = NULL;
        xf_small = NULL;
        xd = NULL;
        use_xft = 0;
    }
#endif

    if (pm != 0) {
        XFreePixmap(dpy, pm);
        pm = 0;
    }

    XFreeGC(dpy, gc);
    XDestroyWindow(dpy, win);
    XCloseDisplay(dpy);
    dpy = NULL;
    mapped = 0;
#ifdef HAVE_XFT
    /* Gives back what FcInit (XftInit) made: its tables are not freed
       otherwise, and a leak check of a run of the window version says so. */
    FcFini();
#endif
}


void
term_set_title(const char *t)
{
    if (dpy == NULL) {
        return;
    }

    XStoreName(dpy, win, t);
    XFlush(dpy);
}


int
term_is_gui(void)
{
    return 1;
}


const char *
term_charset_notice(void)
{
    return NULL;
}


int
term_is_ascii(void)
{
    return 0;
}


/* The modifier keys that are down: one bit for each of the keys. */
enum {
    HELD_SHIFT_L = 1,
    HELD_SHIFT_R = 2,
    HELD_CTRL_L = 4,
    HELD_CTRL_R = 8,
    HELD_ALT_L = 16,
    HELD_ALT_R = 32
};

static int held;


int
term_modifiers(void)
{
    int m = 0;

    if ((held & (HELD_SHIFT_L | HELD_SHIFT_R)) != 0) {
        m |= KM_SHIFT;
    }

    if ((held & (HELD_CTRL_L | HELD_CTRL_R)) != 0) {
        m |= KM_CTRL;
    }

    if ((held & (HELD_ALT_L | HELD_ALT_R)) != 0) {
        m |= KM_ALT;
    }

    return m;
}


/*
 * A modifier key went down (down is not 0) or up.  Returns 1 if that
 * changes the modifiers that are held, 0 if the key is not a modifier or
 * nothing changed.
 */
static int
modifier_event(XKeyEvent *ev, int down)
{
    KeySym ks = XLookupKeysym(ev, 0);
    int bit = 0;
    int before = term_modifiers();

    switch (ks) {
        case XK_Shift_L:
            bit = HELD_SHIFT_L;
            break;

        case XK_Shift_R:
            bit = HELD_SHIFT_R;
            break;

        case XK_Control_L:
            bit = HELD_CTRL_L;
            break;

        case XK_Control_R:
            bit = HELD_CTRL_R;
            break;

        case XK_Alt_L:
        case XK_Meta_L:
            bit = HELD_ALT_L;
            break;

        case XK_Alt_R:
        case XK_Meta_R:
            bit = HELD_ALT_R;
            break;

        default:
            return 0;
    }

    if (down != 0) {
        held |= bit;
    } else {
        held &= ~bit;
    }

    return term_modifiers() != before;
}


void
term_beep(void)
{
    if (dpy != NULL) {
        XBell(dpy, 30);
    }
}


/* ----------------------------------------------------------------- drawing */

/* The number of times the screen was presented, for a test that counts the
   drawings that a burst of keys makes. */
static unsigned long dump_draws;


static unsigned
dump_mark(unsigned cp);


static void
dump_screen(void)
{
    const char *path = getenv("STRATA_X11_DUMP");

    if (path == NULL || *path == '\0') {
        return;
    }

    dump_draws++;

    char tmp[1100];

    snprintf(tmp, sizeof tmp, "%s.tmp", path);
    FILE *f = fopen(tmp, "w");

    if (f == NULL) {
        return;
    }

    for (int y = 0; y < tb_R; y++) {
        int last = tb_C - 1;

        while (last >= 0 && tb_back[y * tb_C + last].cp == ' ') {
            last--;
        }

        for (int x = 0; x <= last; x++) {
            unsigned cp = tb_back[y * tb_C + x].cp;

            /* The cells of the logo of the name LaTeX are the letters a
               and e for a reader of the dump. */
            cp = cp == TERM_LOGO_A ? 'a' : cp == TERM_LOGO_E ? 'e' : cp;

            /* The marks are written as the window draws them. */
            utf8_put(f, dump_mark(cp));
        }

        fputc('\n', f);
    }

    fprintf(f,
            "\x01"
            "cursor %d %d %d\n",
            tb_cx, tb_cy, tb_cvis);

    /* The size of the grid, for a test that measures the picture. */
    fprintf(f,
            "\x01"
            "grid %d %d %d %d\n",
            tb_C, tb_R, cw, chh);
    /* The busy answer is on the line of the draws, so that the number of
       lines of the dump stays what the tests that count lines expect. */
    fprintf(f,
            "\x01"
            "draws %lu busy %d\n",
            dump_draws, term_busy());
    fclose(f);
    rename(tmp, path);
}


/*
 * The box of a keycap around the n cells that start at x, y: a thin line
 * with rounded corners (a quarter of the height is round, as in the
 * Preview), in the color of the text.
 */
static void
draw_keycap_box(int x, int y, int n, unsigned long pixel)
{
    int x0 = x * cw + 1;
    int y0 = y * chh + 1;
    int x1 = (x + n) * cw - 2;
    int y1 = (y + 1) * chh - 2;
    int r = (y1 - y0) / 5;

    r = r < 2 ? 2 : r;
    XSetForeground(dpy, gc, pixel);
    XDrawLine(dpy, pm, gc, x0 + r, y0, x1 - r, y0);
    XDrawLine(dpy, pm, gc, x0 + r, y1, x1 - r, y1);
    XDrawLine(dpy, pm, gc, x0, y0 + r, x0, y1 - r);
    XDrawLine(dpy, pm, gc, x1, y0 + r, x1, y1 - r);
    XDrawArc(dpy, pm, gc, x0, y0, uns(2 * r), uns(2 * r), 90 * 64, 90 * 64);
    XDrawArc(dpy, pm, gc, x1 - 2 * r, y0, uns(2 * r), uns(2 * r), 0, 90 * 64);
    XDrawArc(dpy, pm, gc, x0, y1 - 2 * r, uns(2 * r), uns(2 * r), 180 * 64,
             90 * 64);
    XDrawArc(dpy, pm, gc, x1 - 2 * r, y1 - 2 * r, uns(2 * r), uns(2 * r),
             270 * 64, 90 * 64);
}


/*
 * The two letters of the name LaTeX that TeX does not set on the baseline:
 * the A is smaller and raised, and the E is lowered.  The cell is the
 * cell of the letter; the background is already drawn.
 */
#ifdef HAVE_XFT
static void
draw_logo_cell(int x, int y, unsigned cp, XftFont *normal, XftColor *fgc)
{
    FcChar32 c = cp == TERM_LOGO_A ? 'A' : 'E';
    int size = normal->ascent + normal->descent;

    if (cp == TERM_LOGO_A) {
        XftFont *f = xf_small != NULL ? xf_small : normal;
        XGlyphInfo gi;
        int raise = asc / 4 < 2 ? 2 : asc / 4;

        XftTextExtents32(dpy, f, &c, 1, &gi);
        XftDrawString32(xd, fgc, f, x * cw + (cw - gi.xOff) / 2,
                        y * chh + asc - raise, &c, 1);
    } else {
        int lower = size / 5 < 2 ? 2 : size / 5;

        if (asc + lower > chh - 1) {
            lower = chh - 1 - asc;
        }

        XftDrawString32(xd, fgc, normal, x * cw, y * chh + asc + lower,
                        &c, 1);
    }
}
#endif


/*
 * Whether a font of the X server has a glyph for the Unicode character cp:
 * the character is in the range of the font and its entry in the table of
 * the sizes has some size.  A font that has one size for all the characters
 * (no table) is taken to have all the characters of its range.
 */
static int
core_has_glyph(const XFontStruct *fs, unsigned cp)
{
    unsigned hi = cp >> 8;
    unsigned lo = cp & 0xFF;

    if (hi < fs->min_byte1 || hi > fs->max_byte1 ||
        lo < fs->min_char_or_byte2 || lo > fs->max_char_or_byte2) {
        return 0;
    }

    if (fs->per_char == NULL) {
        return 1;
    }

    unsigned cols = fs->max_char_or_byte2 - fs->min_char_or_byte2 + 1;
    unsigned at = (hi - fs->min_byte1) * cols + (lo - fs->min_char_or_byte2);
    const XCharStruct *c = &fs->per_char[at];

    return c->width != 0 || c->ascent != 0 || c->descent != 0 ||
           c->lbearing != 0 || c->rbearing != 0;
}


/*
 * The first cell and the number of cells of the keycap that has the cell x
 * of the row y in the cells given: the cells of a keycap are the neighbours
 * of the cell that have the attribute TA_KEY.  A cell that is not of a
 * keycap is a span of one cell.
 */
static void
key_span(const TC *cells, int y, int x, int *first, int *count)
{
    int a = x;
    int b = x;

    if ((cells[y * tb_C + x].attr & TA_KEY) != 0) {
        while (a > 0 && (cells[y * tb_C + a - 1].attr & TA_KEY) != 0) {
            a--;
        }

        while (b + 1 < tb_C && (cells[y * tb_C + b + 1].attr & TA_KEY) != 0) {
            b++;
        }
    }

    *first = a;
    *count = b - a + 1;
}


/*
 * The box of the keycap of n cells that start at x, y, drawn once for the
 * whole keycap in the color of the text of its first cell: a keycap is drawn
 * in runs of cells that have the same look (the cursor, a highlight), and
 * a box for each run would break the keycap into boxes.
 */
static void
draw_key_box(int x, int y, int n, int attr)
{
    CellLook lk;

    color_look(color_active(), attr, &lk);
    mark_dirty(x * cw, y * chh, n * cw, chh);
    draw_keycap_box(x, y, n, pixel_of(lk.fg));
}


/* Whether cp is one of the marks that have sets (layout_mark_best). */
static int
is_mark(unsigned cp)
{
    return cp == 0x25C4 || cp == 0x25BA || cp == TERM_FOCUS_MARK;
}


/*
 * The character that is drawn for the mark cp with the font of the X server
 * fs.  The set of marks is the one that the user chose (term_marks_setting)
 * or, when the user chose none, the first set of which the font has all the
 * glyphs: the triangles, the angle quotation marks, the ASCII signs.
 */
static unsigned
core_mark_of(const XFontStruct *fs, unsigned cp)
{
    int set = term_marks_setting();
    int tri = set == MARKS_TRIANGLES;
    int quo = set == MARKS_QUOTES;

    if (set == MARKS_AUTO) {
        tri = core_has_glyph(fs, 0x25C4) != 0 &&
              core_has_glyph(fs, 0x25BA) != 0;
        quo = core_has_glyph(fs, 0x00AB) != 0 &&
              core_has_glyph(fs, 0x00BB) != 0;
    }

    return layout_mark_best(cp, tri, quo, core_has_glyph(fs, 0x2192));
}


#ifdef HAVE_XFT
/* Whether the font f, or the font that is used for what f lacks, has cp. */
static int
xft_has(XftFont *f, unsigned cp)
{
    return XftCharExists(dpy, f, cp) != 0 ||
           (xf_fb != NULL && XftCharExists(dpy, xf_fb, cp) != 0);
}


/* The same as core_mark_of, for a font of Xft. */
static unsigned
xft_mark_of(XftFont *f, unsigned cp)
{
    int set = term_marks_setting();
    int tri = set == MARKS_TRIANGLES;
    int quo = set == MARKS_QUOTES;

    if (set == MARKS_AUTO) {
        tri = xft_has(f, 0x25C4) != 0 && xft_has(f, 0x25BA) != 0;
        quo = xft_has(f, 0x00AB) != 0 && xft_has(f, 0x00BB) != 0;
    }

    return layout_mark_best(cp, tri, quo, xft_has(f, 0x2192));
}
#endif


/* What is drawn for the mark cp with the regular font, for the dump. */
static unsigned
dump_mark(unsigned cp)
{
    if (is_mark(cp) == 0) {
        return cp;
    }

#ifdef HAVE_XFT
    if (use_xft != 0) {
        return xft_mark_of(xf[0], cp);
    }
#endif

    return core_mark_of(fnt[0], cp);
}


static void
draw_run(int x, int y, int n, int attr)
{
    mark_dirty(x * cw, y * chh, n * cw, chh);

    CellLook lk;

    color_look(color_active(), attr, &lk);
    unsigned long fgp = pixel_of(lk.fg);
    unsigned long bgp = pixel_of(lk.bg);

#ifdef HAVE_XFT
    if (use_xft != 0) {
        int fi = (lk.bold != 0 ? 1 : 0) | (lk.italic != 0 ? 2 : 0);
        XftFont *f = xf[fi] != NULL ? xf[fi] : xf[0];
        XftColor *fgc = xft_of(lk.fg);

        XftDrawRect(xd, xft_of(lk.bg), x * cw, y * chh, uns(n * cw),
                    uns(chh));

        for (int i = 0; i < n; i++) {
            FcChar32 c = tb_back[y * tb_C + x + i].cp;

            if (c == ' ' || c == 0 || c == TERM_IMAGE_CELL) {
                continue;
            }

            if (c == TERM_LOGO_A || c == TERM_LOGO_E) {
                draw_logo_cell(x + i, y, c, f, fgc);

                continue;
            }

            XftFont *ff = f;

            if (is_mark(c) != 0) {
                c = xft_mark_of(f, c);
            }

            if (XftCharExists(dpy, f, c) == 0) {
                if (xf_fb != NULL && XftCharExists(dpy, xf_fb, c) != 0) {
                    ff = xf_fb;
                } else {
                    /* No font that is loaded has the character, so the font
                       would draw its box for a missing glyph: the ASCII
                       look-alike of the cell is drawn instead. */
                    c = uns(layout_ascii_of(c));
                }
            }

            XftDrawString32(xd, fgc, ff, (x + i) * cw, y * chh + asc, &c, 1);
        }

        if (lk.under != 0) {
            XftDrawRect(xd, fgc, x * cw, y * chh + asc + 1, uns(n * cw), 1);
        }

        return;
    }
#endif

    XChar2b *s = malloc(usz(n > 1 ? n : 1) * sizeof *s);

    for (int i = 0; i < n; i++) {
        unsigned cp = tb_back[y * tb_C + x + i].cp;

        if (cp == TERM_IMAGE_CELL) {
            cp = ' ';
        }

        if (cp == TERM_LOGO_A || cp == TERM_LOGO_E) {
            cp = cp == TERM_LOGO_A ? 'A' : 'E';
        }

        if (is_mark(cp) != 0) {
            cp = core_mark_of(fnt[lk.bold != 0 ? 1 : 0], cp);
        }

        /* A character that the font has no glyph for is drawn as its ASCII
           look-alike: the server would draw a box or nothing. */
        if (cp != ' ' && core_has_glyph(fnt[lk.bold != 0 ? 1 : 0], cp) == 0) {
            cp = uns(layout_ascii_of(cp));
        }

        s[i].byte1 = u8(iun(cp >> 8));
        s[i].byte2 = u8(iun(cp & 0xFF));
    }

    XSetForeground(dpy, gc, fgp);
    XSetBackground(dpy, gc, bgp);
    XSetFont(dpy, gc, fnt[lk.bold != 0 ? 1 : 0]->fid);
    XDrawImageString16(dpy, pm, gc, x * cw, y * chh + asc, s, n);

    /* The A of the name LaTeX is raised and its E is lowered: the cell is
       drawn again with the letter moved (the same font, no smaller one). */
    for (int i = 0; i < n; i++) {
        unsigned cp = tb_back[y * tb_C + x + i].cp;

        if (cp == TERM_LOGO_A || cp == TERM_LOGO_E) {
            int off = cp == TERM_LOGO_A ? -(asc / 4 < 2 ? 2 : asc / 4) :
                                          (chh - asc > 3 ? 2 : 1);

            XSetForeground(dpy, gc, bgp);
            XFillRectangle(dpy, pm, gc, (x + i) * cw, y * chh, uns(cw),
                           uns(chh));
            XSetForeground(dpy, gc, fgp);
            XDrawString16(dpy, pm, gc, (x + i) * cw, y * chh + asc + off,
                          &s[i], 1);
        }
    }

    if (lk.under != 0) {
        XDrawLine(dpy, pm, gc, x * cw, y * chh + asc + 1, (x + n) * cw - 1,
                  y * chh + asc + 1);
    }

    free(s);
}


/* ----------------------------------------------------------------- images */
/* The pictures of the last frame, to repair the cells under one that moved. */
static TImage *last_img;
static int last_nimg;


static int
same_image(const TImage *a, const TImage *b)
{
    return a->cx == b->cx && a->cy == b->cy && a->xoff == b->xoff &&
           a->yoff == b->yoff && a->w == b->w && a->h == b->h &&
           a->rgb == b->rgb;
}


/* Cells that a picture covers, as a rectangle of cells. */
static void
image_cells(const TImage *im, int *x0, int *y0, int *x1, int *y1)
{
    *x0 = im->cx;
    *y0 = im->cy;
    *x1 = im->cx + (im->xoff + im->w + cw - 1) / cw;
    *y1 = im->cy + (im->yoff + im->h + chh - 1) / chh;
}


/* A picture that is gone or has moved: its cells must be drawn again. */
static void
forget_images(void)
{
    for (int i = 0; i < last_nimg; i++) {
        int still = 0;

        for (int j = 0; j < tb_nimg; j++) {
            if (same_image(&last_img[i], &tb_img[j]) != 0) {
                still = 1;
            }
        }

        if (still != 0) {
            continue;
        }

        int x0;
        int y0;
        int x1;
        int y1;

        image_cells(&last_img[i], &x0, &y0, &x1, &y1);

        for (int y = y0; y < y1 && y < tb_R; y++) {
            for (int x = x0; x < x1 && x < tb_C; x++) {
                if (y >= 0 && x >= 0) {
                    tb_front[y * tb_C + x].cp = 0xFFFF;
                }
            }
        }
    }
}


/* The cursor box of the last frame, to repair what it covered. */
static TBox last_box;


/* The pixels of a cursor box, with room for its two pixel line. */
static void
box_rect(const TBox *b, int *x0, int *y0, int *x1, int *y1)
{
    *x0 = b->cx * cw + b->xoff - 3;
    *y0 = b->cy * chh + b->yoff - 3;
    *x1 = *x0 + b->w + 6;
    *y1 = *y0 + b->h + 6;
}


/* 1 when a box or a panel of this frame covers a cell of the cursor box. */
static int
box_covered(const TBox *b)
{
    int x0;
    int y0;
    int x1;
    int y1;

    box_rect(b, &x0, &y0, &x1, &y1);

    for (int i = 0; i < tb_npopup; i++) {
        const TRect *r = &tb_popup[i];

        if (r->x <= x1 / cw && r->x + r->w - 1 >= x0 / cw &&
            r->y <= y1 / chh && r->y + r->h - 1 >= y0 / chh) {
            return 1;
        }
    }

    return 0;
}


static void
forget_box(void)
{
    if (last_box.valid == 0 ||
        (tb_cbox.valid != 0 && memcmp(&last_box, &tb_cbox, sizeof last_box) ==
                                   0)) {
        return;
    }

    int x0;
    int y0;
    int x1;
    int y1;

    box_rect(&last_box, &x0, &y0, &x1, &y1);

    for (int y = y0 / chh; y <= y1 / chh && y < tb_R; y++) {
        for (int x = x0 / cw; x <= x1 / cw && x < tb_C; x++) {
            if (x >= 0 && y >= 0) {
                tb_front[y * tb_C + x].cp = 0xFFFF;
            }
        }
    }
}


/*
 * How a pixel is stored on this display: the visual must be of the class
 * TrueColor, and its masks say which bits of a pixel are red, green and
 * blue.  The pixels of a picture are made from these masks; no layout is
 * assumed (the common one is 32 bits with the masks ff0000, ff00 and ff, but
 * a display of 16 bits or of 30 bits has others).
 */
typedef struct {
    int ok;
    int bytes; /* in a pixel of the format that the server uses */
    unsigned long max[3]; /* the largest value of red, green and blue */
    int shift[3];
    char why[160];
} PixFormat;


/* The place of the lowest bit of a mask and the number of bits in it. */
static void
mask_place(unsigned long mask, int *shift, unsigned long *max)
{
    *shift = 0;

    while (mask != 0 && (mask & 1UL) == 0) {
        mask >>= 1;
        (*shift)++;
    }

    *max = mask;
}


/* Work out how the pixels of a picture are stored (once). */
static const PixFormat *
pix_format(void)
{
    static PixFormat pf;
    static int done;

    if (done != 0) {
        return &pf;
    }

    done = 1;

    int scr = DefaultScreen(dpy);
    const Visual *vis = DefaultVisual(dpy, scr);
    int depth = DefaultDepth(dpy, scr);
    int n = 0;
    XPixmapFormatValues *fv = XListPixmapFormats(dpy, &n);
    int bits = 0;

    for (int i = 0; fv != NULL && i < n; i++) {
        if (fv[i].depth == depth) {
            bits = fv[i].bits_per_pixel;
        }
    }

    if (fv != NULL) {
        XFree(fv);
    }

    if (vis->class != TrueColor) {
        snprintf(pf.why, sizeof pf.why, "The display has no TrueColor "
                 "visual (depth %d), so pictures cannot be shown", depth);

        return &pf;
    }

    if (bits != 16 && bits != 24 && bits != 32) {
        snprintf(pf.why, sizeof pf.why, "The display stores a pixel in %d "
                 "bits (depth %d), so pictures cannot be shown", bits, depth);

        return &pf;
    }

    mask_place(vis->red_mask, &pf.shift[0], &pf.max[0]);
    mask_place(vis->green_mask, &pf.shift[1], &pf.max[1]);
    mask_place(vis->blue_mask, &pf.shift[2], &pf.max[2]);

    if (pf.max[0] == 0 || pf.max[1] == 0 || pf.max[2] == 0) {
        snprintf(pf.why, sizeof pf.why, "The visual of the display has an "
                 "empty color mask, so pictures cannot be shown");

        return &pf;
    }

    pf.bytes = bits / 8;
    pf.ok = 1;

    return &pf;
}


int
term_images_supported(char *why, size_t cap)
{
    const PixFormat *pf;

    if (dpy == NULL) {
        str_copy(why, cap, "There is no display");

        return 0;
    }

    pf = pix_format();

    if (pf->ok == 0) {
        str_copy(why, cap, pf->why);
    }

    return pf->ok;
}


/* The pixels of a picture, as the server stores them; NULL if not made. */
static char *
image_pixels(const TImage *im, const PixFormat *pf, int *bpl)
{
    unsigned long lut[3][256];
    int lsb = ImageByteOrder(dpy) == LSBFirst;
    int bytes = pf->bytes;
    size_t stride = ((usz(im->w) * usz(bytes) * 8 + 31) / 32) * 4;
    char *data = calloc(usz(im->h) > 0 ? usz(im->h) : 1, stride);

    if (data == NULL) {
        return NULL;
    }

    for (int c = 0; c < 3; c++) {
        for (int v = 0; v < 256; v++) {
            unsigned long level = uns(v);

            lut[c][v] = (level * pf->max[c] / 255UL) << pf->shift[c];
        }
    }

    for (int y = 0; y < im->h; y++) {
        for (int x = 0; x < im->w; x++) {
            const uint8_t *in = im->rgb + 3 * (usz(y) * usz(im->w) + usz(x));
            unsigned long v = lut[0][in[0]] | lut[1][in[1]] | lut[2][in[2]];
            char *o = data + usz(y) * stride + usz(x) * usz(bytes);

            for (int b = 0; b < bytes; b++) {
                o[lsb != 0 ? b : bytes - 1 - b] = chr(iun((v >> (8 * b)) &
                                                           0xFFUL));
            }
        }
    }

    *bpl = isz(stride);

    return data;
}


/* Paint the pictures over the cells that are still free for them. */
static void
paint_images(void)
{
    for (int i = 0; i < tb_nimg; i++) {
        const TImage *im = &tb_img[i];
        int x0;
        int y0;
        int x1;
        int y1;

        image_cells(im, &x0, &y0, &x1, &y1);

        const PixFormat *pf = pix_format();
        int bpl = 0;
        char *data = pf->ok != 0 && im->rgb != NULL && im->w > 0 &&
                             im->h > 0 ?
                         image_pixels(im, pf, &bpl) :
                         NULL;
        XImage *xi = NULL;

        /* A picture that cannot be turned into pixels of this display is
           left out: the cells stay as they were drawn and nothing that is
           not a picture is put on the screen. */
        if (data != NULL) {
            xi = XCreateImage(dpy, DefaultVisual(dpy, DefaultScreen(dpy)),
                              uns(DefaultDepth(dpy, DefaultScreen(dpy))),
                              ZPixmap, 0, data, uns(im->w), uns(im->h), 32,
                              bpl);
        }

        if (xi == NULL) {
            free(data);

            continue;
        }

        for (int y = y0; y < y1 && y < tb_R; y++) {
            for (int x = x0; x < x1 && x < tb_C; x++) {
                if (y < 0 || x < 0 ||
                    tb_back[y * tb_C + x].cp != TERM_IMAGE_CELL) {
                    continue;
                }

                int px0 = x * cw;
                int py0 = y * chh;
                int ix = px0 - (im->cx * cw + im->xoff);
                int iy = py0 - (im->cy * chh + im->yoff);
                int sx = ix < 0 ? 0 : ix;
                int sy = iy < 0 ? 0 : iy;
                int dx = px0 + (sx - ix);
                int dy = py0 + (sy - iy);
                int w = cw - (sx - ix);
                int h = chh - (sy - iy);

                if (sx + w > im->w) {
                    w = im->w - sx;
                }

                if (sy + h > im->h) {
                    h = im->h - sy;
                }

                XSetForeground(dpy, gc, pixel_of(normal_bg()));
                XFillRectangle(dpy, pm, gc, px0, py0, uns(cw), uns(chh));

                if (w > 0 && h > 0) {
                    XPutImage(dpy, pm, gc, xi, sx, sy, dx, dy, uns(w),
                              uns(h));
                }

                mark_dirty(px0, py0, cw, chh);
            }
        }

        xi->data = NULL;
        XDestroyImage(xi);
        free(data);
    }

    /* The list is kept as it is; when it cannot be copied the next frame
       repairs nothing under a moved picture. */
    TImage *kept = realloc(last_img, usz(tb_nimg > 0 ? tb_nimg : 1) *
                                         sizeof *kept);

    if (kept != NULL) {
        last_img = kept;

        if (tb_nimg > 0) {
            memcpy(last_img, tb_img, usz(tb_nimg) * sizeof *last_img);
        }

        last_nimg = tb_nimg;
    } else {
        last_nimg = 0;
    }
}


int
term_gui_info(int *cell_w, int *cell_h, unsigned *fg, unsigned *bg)
{
    if (dpy == NULL) {
        return 0;
    }

    *cell_w = cw;
    *cell_h = chh;
    *fg = color_active()->pair[CK_NORMAL].fg;
    *bg = normal_bg();

    return 1;
}


void
term_present(void)
{
    if (dpy == NULL) {
        return;
    }

    /* The colors changed: the background is made again and every cell. */
    if (drawn_generation != color_generation()) {
        drawn_generation = color_generation();
        make_picture();
        tb_invalidate();
        forget_images();
        mark_dirty(0, 0, tb_C * cw, tb_R * chh);
    }

    /* A panel that opens over the picture hides it, and its outline too. */
    if (tb_cbox.valid != 0 && box_covered(&tb_cbox) != 0) {
        tb_cbox.valid = 0;
    }

    forget_images();
    forget_box();

    int cvis = tb_cvis != 0 && tb_cbox.valid == 0;

    if (pvis != 0 && (pcx != tb_cx || pcy != tb_cy || cvis == 0) &&
        pcx >= 0 && pcy >= 0 && pcx < tb_C && pcy < tb_R) {
        int f0;
        int fn;

        /* The cursor covers the entire keycap, so the whole keycap is drawn
           again when the cursor leaves it. */
        key_span(tb_front, pcy, pcx, &f0, &fn);

        for (int i = 0; i < fn; i++) {
            tb_front[pcy * tb_C + f0 + i].cp = 0xFFFF;
        }
    }

    /* The cells of a row that were drawn in this frame. */
    unsigned char *touched = calloc(usz(tb_C > 0 ? tb_C : 1), 1);

    for (int y = 0; y < tb_R; y++) {
        int x = 0;

        while (x < tb_C) {
            TC *b = &tb_back[y * tb_C + x];
            TC *f = &tb_front[y * tb_C + x];

            if (b->cp == f->cp && b->attr == f->attr) {
                x++;
                continue;
            }

            int a = iun(b->attr);
            int n = 0;

            while (x + n < tb_C) {
                TC *bb = &tb_back[y * tb_C + x + n];
                TC *ff = &tb_front[y * tb_C + x + n];

                if (iun(bb->attr) != a ||
                    (bb->cp == ff->cp && bb->attr == ff->attr)) {
                    break;
                }

                n++;
            }

            draw_run(x, y, n, a);

            for (int i = 0; i < n; i++) {
                tb_front[y * tb_C + x + i] = tb_back[y * tb_C + x + i];
                touched[x + i] = 1;
            }

            x += n;
        }

        /* The box of a keycap is drawn once for the whole keycap, when one
           of its cells was drawn in this frame. */
        for (int c = 0; c < tb_C;) {
            if ((tb_back[y * tb_C + c].attr & TA_KEY) == 0) {
                c++;
                continue;
            }

            int f0;
            int fn;
            int any = 0;

            key_span(tb_back, y, c, &f0, &fn);

            for (int i = 0; i < fn; i++) {
                any |= touched[f0 + i];
            }

            if (any != 0) {
                draw_key_box(f0, y, fn, iun(tb_back[y * tb_C + f0].attr));
            }

            c = f0 + fn;
        }

        memset(touched, 0, usz(tb_C));
    }

    free(touched);

    paint_images();

    if (tb_cbox.valid != 0) {
        int x0;
        int y0;
        int x1;
        int y1;

        box_rect(&tb_cbox, &x0, &y0, &x1, &y1);
        XSetForeground(dpy, gc, pixel_of(color_active()->pair[CK_CURSOR].bg));
        XSetLineAttributes(dpy, gc, 2, LineSolid, CapButt, JoinMiter);
        XDrawRectangle(dpy, pm, gc, x0 + 1, y0 + 1, uns(x1 - x0 - 2),
                       uns(y1 - y0 - 2));
        XSetLineAttributes(dpy, gc, 0, LineSolid, CapButt, JoinMiter);
        mark_dirty(x0, y0, x1 - x0, y1 - y0);
    }

    if (cvis != 0 && tb_cx >= 0 && tb_cy >= 0 && tb_cx < tb_C &&
        tb_cy < tb_R) {
        int f0;
        int fn;
        int ca = iun(tb_back[tb_cy * tb_C + tb_cx].attr & 0xFF) | TS_CURSOR;

        /* The cursor on a keycap covers the entire keycap, which stays
           whole: its cells are drawn in the colors of the cursor and its
           box once around all of them. */
        key_span(tb_back, tb_cy, tb_cx, &f0, &fn);
        draw_run(f0, tb_cy, fn, ca);

        if ((ca & TA_KEY) != 0) {
            draw_key_box(f0, tb_cy, fn, ca);
        }
    }

    /* Show what changed, all at once. */
    if (dirty_x1 > dirty_x0 && dirty_y1 > dirty_y0) {
        XCopyArea(dpy, pm, win, gc, dirty_x0, dirty_y0,
                  uns(dirty_x1 - dirty_x0), uns(dirty_y1 - dirty_y0), dirty_x0,
                  dirty_y0);
    }

    dirty_x0 = INT_MAX;
    dirty_y0 = INT_MAX;
    dirty_x1 = -1;
    dirty_y1 = -1;

    pcx = tb_cx;
    pcy = tb_cy;
    pvis = cvis;
    last_box = tb_cbox;
    XFlush(dpy);
    dump_screen();
}


/* ------------------------------------------------------------------- input */
static int
latin1_to_437(unsigned c)
{
    for (int i = 0x80; i < 256; i++) {
        if (cp437_uni[i] == c) {
            return i;
        }
    }

    return -1;
}


static int
map_key(XKeyEvent *ev)
{
    char buf[16];
    KeySym ks;
    int n = XLookupString(ev, buf, sizeof buf, &ks, NULL);
    int m = 0;

    if ((ev->state & ShiftMask) != 0) {
        m |= KM_SHIFT;
    }

    if ((ev->state & ControlMask) != 0) {
        m |= KM_CTRL;
    }

    if ((ev->state & Mod1Mask) != 0) {
        m |= KM_ALT;
    }

    switch (ks) {
        case XK_Up:
        case XK_KP_Up:
            return K_UP | m;

        case XK_Down:
        case XK_KP_Down:
            return K_DOWN | m;

        case XK_Left:
        case XK_KP_Left:
            return K_LEFT | m;

        case XK_Right:
        case XK_KP_Right:
            return K_RIGHT | m;

        case XK_Home:
        case XK_KP_Home:
            return K_HOME | m;

        case XK_End:
        case XK_KP_End:
            return K_END | m;

        case XK_Prior:
        case XK_KP_Prior:
            return K_PGUP | m;

        case XK_Next:
        case XK_KP_Next:
            return K_PGDN | m;

        case XK_Insert:
        case XK_KP_Insert:
            return K_INS | m;

        case XK_Delete:
        case XK_KP_Delete:
            return K_DEL | m;

        case XK_Escape:
            return K_ESC;

        case XK_BackSpace:
            return K_BKSP | (m & KM_ALT);

        case XK_ISO_Left_Tab:
            return K_BTAB;

        case XK_Tab:
            return (m & KM_SHIFT) != 0 ? K_BTAB : 9;

        case XK_Return:
        case XK_KP_Enter:
            return 13;

        /* the Keypad + - * keys (outline control) */
        case XK_KP_Add:
            return '+' | KM_ALT;

        case XK_KP_Subtract:
            return '-' | KM_ALT;

        case XK_KP_Multiply:
            return '*' | KM_ALT;

        case XK_Shift_L:
        case XK_Shift_R:
        case XK_Control_L:
        case XK_Control_R:
        case XK_Alt_L:
        case XK_Alt_R:
        case XK_Meta_L:
        case XK_Meta_R:
        case XK_Caps_Lock:
        case XK_Num_Lock:
        case XK_Scroll_Lock:
        case XK_Super_L:
        case XK_Super_R:
        case XK_ISO_Level3_Shift:
        case XK_Mode_switch:
            return K_NONE;

        default:
            break;
    }

    if (ks >= XK_F1 && ks <= XK_F12) {
        return (K_F(1) + isz(ks - XK_F1)) | m;
    }

    /* Ctrl-Shift-Space is the no-break space.  Ctrl-Space does nothing. */
    if (ks == XK_space && (m & KM_CTRL) != 0 && (m & KM_ALT) == 0) {
        if ((m & KM_SHIFT) != 0) {
            return K_NBSP;
        }

        return K_NONE;
    }

    /*
     * Ctrl-/ is Undo, the same key as in a terminal (the byte 1F).  Xlib
     * gives it for a US layout; another layout may give nothing, so the
     * keysym decides.
     */
    if (ks == XK_slash && (m & KM_CTRL) != 0 && (m & KM_ALT) == 0) {
        return 0x1F;
    }

    if (n >= 1) {
        uint8_t c = u8(buf[0]);

        if ((m & KM_ALT) != 0) {
            return (c < 0x20) ? ((c + 0x60) | KM_ALT | KM_CTRL) : (c | KM_ALT);
        }

        if (c >= 0xA0) {
            int k = latin1_to_437(c);

            return k < 0 ? K_NONE : k;
        }

        if (c == 0x7f) {
            return K_DEL;
        }

        return c;
    }

    return K_NONE;
}

/* The mode of the mouse for the current read and the last click. */
static int mouse_mode;
static int click_row;
static int click_col;


void
term_mouse_mode(int mode)
{
    mouse_mode = mode;
}


void
term_mouse_cell(int *row, int *col)
{
    *row = click_row;
    *col = click_col;
}


/* A step of the wheel in a list is three rows, and Ctrl makes it a page. */
#define WHEEL_ROWS 3


/*
 * A press of a mouse button.  Returns the key that stands for it, or
 * K_NONE when the event is dropped.  The keys are the ones a list already
 * knows (MOUSE_WHEEL_KEYS), or the mouse keys of the Editor (MOUSE_EDITOR).
 */
static int
button_event(const XButtonEvent *b)
{
    int ctrl = (b->state & ControlMask) != 0;

    if (mouse_mode == MOUSE_OFF) {
        return K_NONE;
    }

    if (b->button == Button4 || b->button == Button5) {
        int up = b->button == Button4;

        if (mouse_mode == MOUSE_PANEL) {
            return K_NONE;
        }

        if (mouse_mode == MOUSE_EDITOR) {
            return (up != 0 ? K_WHEEL_UP : K_WHEEL_DOWN) |
                   (ctrl != 0 ? KM_CTRL : 0);
        }

        if (ctrl != 0) {
            return up != 0 ? K_PGUP : K_PGDN;
        }

        int keys[WHEEL_ROWS - 1];

        for (int i = 0; i < WHEEL_ROWS - 1; i++) {
            keys[i] = up != 0 ? K_UP : K_DOWN;
        }

        term_inject(keys, WHEEL_ROWS - 1);

        return up != 0 ? K_UP : K_DOWN;
    }

    if (b->button == Button1 &&
        (mouse_mode == MOUSE_EDITOR || mouse_mode == MOUSE_PANEL) &&
        cw > 0 && chh > 0 && b->x >= 0 && b->y >= 0) {
        click_row = b->y / chh;
        click_col = b->x / cw;

        return K_CLICK;
    }

    return K_NONE;
}


/* handle one pending event; returns a key, K_RESIZE, K_NONE (event
   consumed), or -2 when none pending */


static int
handle_event(void)
{
    if (XPending(dpy) == 0) {
        return -2;
    }

    XEvent e;

    XNextEvent(dpy, &e);

    switch (e.type) {
        case Expose:
            /* Moving or uncovering the window sends many of these; merge
               them and put the picture back with one copy. */
            while (XCheckTypedWindowEvent(dpy, win, Expose, &e)) {
            }

            copy_all();
            XFlush(dpy);

            return K_NONE;

        case ConfigureNotify: {
            int rows = e.xconfigure.height / chh;

            win_pw = e.xconfigure.width;
            win_ph = e.xconfigure.height;

            /* A change of the width is refused: ask for the width back. */
            if (e.xconfigure.width != fixed_cols * cw) {
                XResizeWindow(dpy, win, uns(fixed_cols * cw),
                              uns(e.xconfigure.height));
            }

            if (rows < MIN_ROWS) {
                rows = MIN_ROWS;
            }

            if (rows > max_rows) {
                rows = max_rows;
            }

            if (rows != tb_R) {
                tb_resize(rows, fixed_cols);
                make_picture();
                pending_rows = rows;
                gettimeofday(&pending_since, NULL);
                paint_margin();

                return K_RESIZE;
            }

            paint_margin();

            return K_NONE;
        }

        case KeyPress:
            if (modifier_event(&e.xkey, 1) != 0) {
                return K_RESIZE;
            }

            return map_key(&e.xkey);

        case ButtonPress:
            return button_event(&e.xbutton);

        case KeyRelease:
            if (modifier_event(&e.xkey, 0) != 0) {
                return K_RESIZE;
            }

            return K_NONE;

        case FocusOut:
            /* The release of a key is not seen when the focus is gone. */
            if (held != 0) {
                held = 0;

                return K_RESIZE;
            }

            return K_NONE;

        case ClientMessage:
            /* window close = Ctrl-Q */
            if (lsz(e.xclient.data.l[0]) == wm_delete) {
                return 17;
            }
            return K_NONE;

        case MappingNotify:
            XRefreshKeyboardMapping(&e.xmapping);
            return K_NONE;

        default:
            break;
    }

    return K_NONE;
}


int
term_raw_pending(void)
{
    return XPending(dpy) > 0 ? 1 : 0;
}


int
term_raw_key_pending(void)
{
    XEvent ev;

    if (XCheckTypedEvent(dpy, KeyPress, &ev) == 0) {
        return 0;
    }

    XPutBackEvent(dpy, &ev);

    return 1;
}


int
term_getkey_raw(int timeout_ms)
{
    int fd = ConnectionNumber(dpy);

    for (;;) {
        int k;

        while ((k = handle_event()) != -2) {
            if (k != K_NONE) {
                return k;
            }
        }

        fd_set rd;
        FD_ZERO(&rd);
        FD_SET(fd, &rd);
        struct timeval tv;
        struct timeval *tp = NULL;

        int early = 0;

        save_rows_settled();

        if (timeout_ms >= 0) {
            tv.tv_sec = timeout_ms / 1000;
            tv.tv_usec = (timeout_ms % 1000) * 1000;
            tp = &tv;
        }

        if (pending_rows != 0) {
            /* Wake up when the height has settled. */
            long left = SAVE_DELAY_MS - waited_ms();

            if (left < 1) {
                left = 1;
            }

            if (timeout_ms < 0 || timeout_ms > left) {
                tv.tv_sec = left / 1000;
                /* The field is an int on some systems and a long on others. */
                tv.tv_usec = (suseconds_t) ((left % 1000) * 1000);
                tp = &tv;
                early = 1;
            }
        }

        int r = select(fd + 1, &rd, NULL, NULL, tp);

        if (r == 0 && early != 0) {
            continue;
        }

        if (r == 0) {
            return K_NONE;
        }

        if (r < 0) {
            continue;
        }
    }
}


/*
 * The connection to the display is lost (the X server ended, or the
 * connection was cut).  Xlib calls this handler, and the program may not go
 * on: the hook of the program runs first, as it does when the terminal of a
 * text-mode run is gone (term_on_hangup), then the program ends.
 */
static void (*hangup_hook)(void);


static int
display_lost(Display *d UNUSED)
{
    if (hangup_hook != NULL) {
        hangup_hook();
    }

    log_error("term: the connection to the display of process %d is lost: "
              "the program ends", getpid());
    _exit(1);
}


void
term_on_hangup(void (*hook)(void))
{
    hangup_hook = hook;
    XSetIOErrorHandler(display_lost);
}


/*
 * The window version has no handler for the signals that end a program, so
 * the Editor would die at once and leave the Viewers that it opened (W150).
 * The hook runs first, then the signal takes its usual course.
 */
static void (*fatal_hook)(void);


static void
x11_on_fatal(int s)
{
    if (fatal_hook != NULL) {
        fatal_hook();
    }

    signal(s, SIG_DFL);
    raise(s);
}


void
term_on_fatal(void (*hook)(void))
{
    static const int fatal[] = {SIGHUP, SIGINT, SIGQUIT, SIGTERM};

    fatal_hook = hook;

    for (size_t i = 0; i < sizeof fatal / sizeof fatal[0]; i++) {
        struct sigaction sa;

        memset(&sa, 0, sizeof sa);
        sa.sa_handler = x11_on_fatal;
        sigemptyset(&sa.sa_mask);
        sigaction(fatal[i], &sa, NULL);
    }
}


void
term_stop_blocking(void)
{
}


void
term_idle(void)
{
    if (dpy == NULL) {
        return;
    }

    while (handle_event() != -2) {
        /* drain every pending event */
    }

    save_rows_settled();
}
