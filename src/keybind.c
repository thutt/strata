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

/* keybind.c - the keys of the commands; see keybind.h and KEY-ASSIGN.txt. */
#include "keybind.h"
#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

/* The line that tells which version of the file this is. */
#define KB_VERSION_WORD "strata-keys"
#define KB_VERSION 1


/* ----------------------------------------------------------- the keys */
static int
word_is(const char *s, size_t len, const char *word)
{
    if (strlen(word) != len) {
        return 0;
    }

    for (size_t i = 0; i < len; i++) {
        if (tolower((unsigned char) s[i]) != word[i]) {
            return 0;
        }
    }

    return 1;
}


int
keyspec_parse(const char *text, KeySpec *out)
{
    KeySpec k = {0, 0};
    const char *p = text;

    while (*p == ' ' || *p == '\t') {
        p++;
    }

    for (;;) {
        size_t len = 0;

        while (p[len] != '\0' && p[len] != '-' && p[len] != ' ' &&
               p[len] != '\t' && p[len] != '\n' && p[len] != '\r') {
            len++;
        }

        if (len == 0) {
            return -1;
        }

        if (p[len] == '-') {
            int bit = word_is(p, len, "ctrl")  ? KB_CTRL :
                      word_is(p, len, "alt")   ? KB_ALT :
                      word_is(p, len, "shift") ? KB_SHIFT :
                                                 0;

            if (bit == 0 || (k.mods & bit) != 0) {
                return -1;
            }

            k.mods |= bit;
            p += len + 1;

            continue;
        }

        if ((p[0] != 'F' && p[0] != 'f') || len < 2 || len > 3) {
            return -1;
        }

        int n = 0;

        for (size_t i = 1; i < len; i++) {
            if (isdigit((unsigned char) p[i]) == 0) {
                return -1;
            }

            n = n * 10 + (p[i] - '0');
        }

        const char *rest = p + len;

        while (*rest == ' ' || *rest == '\t' || *rest == '\n' ||
               *rest == '\r') {
            rest++;
        }

        if (n < 1 || n > 12 || *rest != '\0' || p[1] == '0') {
            return -1;
        }

        k.n = n;
        *out = k;

        return 0;
    }
}


void
keyspec_name(KeySpec k, char *out, size_t cap)
{
    if (k.n < 1 || k.n > 12) {
        snprintf(out, cap, "none");

        return;
    }

    snprintf(out, cap, "%s%s%sF%d", (k.mods & KB_CTRL) != 0 ? "Ctrl-" : "",
             (k.mods & KB_ALT) != 0 ? "Alt-" : "",
             (k.mods & KB_SHIFT) != 0 ? "Shift-" : "", k.n);
}


int
keyspec_equal(KeySpec a, KeySpec b)
{
    return a.mods == b.mods && a.n == b.n;
}


const char *
kb_reserved(KeySpec k)
{
    if (k.n < 1 || k.n > 12) {
        return "That is not a function key";
    }

    if (k.mods == 0 && k.n == 1) {
        return "F1 is the Help key of every panel";
    }

    if (k.mods == 0 && k.n == 12) {
        return "F12 opens the menu";
    }

    if ((k.mods & KB_CTRL) != 0 && (k.mods & KB_ALT) != 0) {
        return "Ctrl with Alt is kept by the system (the virtual consoles)";
    }

    return NULL;
}


/* ------------------------------------------------------- the commands */
void
kb_init(KeyBinds *kb, const KeyCmd *cmd, int n)
{
    memset(kb, 0, sizeof *kb);
    kb->cmd = cmd;
    kb->ncmd = n > KB_MAXCMD ? KB_MAXCMD : n;
    snprintf(kb->env, sizeof kb->env, "auto");
    snprintf(kb->env_used, sizeof kb->env_used, "none");

    for (int i = 0; i < kb->ncmd; i++) {
        kb->key[i] = cmd[i].def;
        kb->how[i] = KB_DEFAULT;
    }
}


int
kb_find_cmd(const KeyBinds *kb, const char *id)
{
    for (int i = 0; i < kb->ncmd; i++) {
        if (strcmp(kb->cmd[i].id, id) == 0) {
            return i;
        }
    }

    return -1;
}


int
kb_find_key(const KeyBinds *kb, KeySpec k)
{
    if (k.n < 1) {
        return -1;
    }

    for (int i = 0; i < kb->ncmd; i++) {
        if (keyspec_equal(kb->key[i], k) != 0) {
            return i;
        }
    }

    return -1;
}


int
kb_assign(KeyBinds *kb, int cmd, KeySpec k, int force, int *other)
{
    if (cmd < 0 || cmd >= kb->ncmd || kb->cmd[cmd].fixed == KB_FIXED_KEY) {
        return KB_FIXED;
    }

    if (kb_reserved(k) != NULL) {
        return KB_RESERVED;
    }

    int o = kb_find_key(kb, k);

    if (o == cmd) {
        kb->how[cmd] = keyspec_equal(k, kb->cmd[cmd].def) != 0 ? KB_DEFAULT :
                                                                  KB_USER;

        return KB_OK;
    }

    if (o >= 0) {
        if (other != NULL) {
            *other = o;
        }

        if (kb->cmd[o].fixed != KB_FREE) {
            return KB_RESERVED;
        }

        if (force == 0) {
            return KB_CONFLICT;
        }

        kb->key[o].mods = 0;
        kb->key[o].n = 0;
        kb->how[o] = KB_USER;
    }

    kb->key[cmd] = k;
    kb->how[cmd] = keyspec_equal(k, kb->cmd[cmd].def) != 0 ? KB_DEFAULT :
                                                             KB_USER;

    return KB_OK;
}


int
kb_unassign(KeyBinds *kb, int cmd, int *other)
{
    if (cmd < 0 || cmd >= kb->ncmd || kb->how[cmd] != KB_USER) {
        return KB_NOT_ASSIGNED;
    }

    int o = kb_find_key(kb, kb->cmd[cmd].def);

    if (o >= 0 && o != cmd) {
        if (other != NULL) {
            *other = o;
        }

        return KB_CONFLICT;
    }

    kb->key[cmd] = kb->cmd[cmd].def;
    kb->how[cmd] = KB_DEFAULT;

    return KB_OK;
}


/* ------------------------------------------------------ environments */
/*
 * What each environment keeps for itself, from docs/KEYS-ENVIRONMENTS.txt
 * (the study W29, section 4): the keys that never arrive in the Editor.
 * The lists end with an entry whose key is 0.
 */
#define FK(m, n) {(m), (n)}
#define END_OF_LIST {0, 0}

static const KeySpec taken_gnome[] = {
    FK(KB_ALT, 1), FK(KB_ALT, 2), FK(KB_ALT, 4), FK(KB_ALT, 5),
    FK(KB_ALT, 6), FK(KB_ALT, 7), FK(KB_ALT, 8), FK(KB_ALT, 10),
    END_OF_LIST};

static const KeySpec taken_xfce[] = {
    FK(KB_CTRL, 1), FK(KB_CTRL, 2), FK(KB_CTRL, 3), FK(KB_CTRL, 4),
    FK(KB_CTRL, 5), FK(KB_CTRL, 6), FK(KB_CTRL, 7), FK(KB_CTRL, 8),
    FK(KB_CTRL, 9), FK(KB_CTRL, 10), FK(KB_CTRL, 11), FK(KB_CTRL, 12),
    FK(KB_ALT, 1), FK(KB_ALT, 2), FK(KB_ALT, 3), FK(KB_ALT, 4),
    FK(KB_ALT, 6), FK(KB_ALT, 7), FK(KB_ALT, 8), FK(KB_ALT, 9),
    FK(KB_ALT, 10), FK(KB_ALT, 11), END_OF_LIST};

static const KeySpec taken_kde[] = {
    FK(KB_ALT, 2), FK(KB_ALT, 3), FK(KB_ALT, 4), FK(KB_CTRL, 1),
    FK(KB_CTRL, 2), FK(KB_CTRL, 3), FK(KB_CTRL, 4), FK(KB_CTRL, 7),
    FK(KB_CTRL, 9), FK(KB_CTRL, 10), FK(KB_CTRL, 12), END_OF_LIST};

/* The Linux console: no Ctrl or Alt key; Shift-F1 to F10 are F11 to F20. */
static const KeySpec taken_console[] = {
    FK(KB_CTRL, 1), FK(KB_CTRL, 2), FK(KB_CTRL, 3), FK(KB_CTRL, 4),
    FK(KB_CTRL, 5), FK(KB_CTRL, 6), FK(KB_CTRL, 7), FK(KB_CTRL, 8),
    FK(KB_CTRL, 9), FK(KB_CTRL, 10), FK(KB_CTRL, 11), FK(KB_CTRL, 12),
    FK(KB_ALT, 1), FK(KB_ALT, 2), FK(KB_ALT, 3), FK(KB_ALT, 4),
    FK(KB_ALT, 5), FK(KB_ALT, 6), FK(KB_ALT, 7), FK(KB_ALT, 8),
    FK(KB_ALT, 9), FK(KB_ALT, 10), FK(KB_ALT, 11), FK(KB_ALT, 12),
    FK(KB_SHIFT, 1), FK(KB_SHIFT, 2), FK(KB_SHIFT, 3), FK(KB_SHIFT, 4),
    FK(KB_SHIFT, 5), FK(KB_SHIFT, 6), FK(KB_SHIFT, 7), FK(KB_SHIFT, 8),
    FK(KB_SHIFT, 9), FK(KB_SHIFT, 10), END_OF_LIST};

static const KeySpec taken_none[] = {END_OF_LIST};

/*
 * The keys that a moved command may get, in this order, in a desktop: the
 * Alt key that no desktop of the study uses, Shift with the function keys
 * that no Editor command has, then Shift and Ctrl, then Shift and Alt.
 */
static const KeySpec spare_desktop[] = {
    FK(KB_ALT, 11), FK(KB_SHIFT, 2), FK(KB_SHIFT, 3), FK(KB_SHIFT, 4),
    FK(KB_SHIFT, 5), FK(KB_SHIFT, 6), FK(KB_SHIFT, 9), FK(KB_SHIFT, 11),
    FK(KB_SHIFT, 12), FK(KB_SHIFT | KB_CTRL, 1), FK(KB_SHIFT | KB_CTRL, 2),
    FK(KB_SHIFT | KB_CTRL, 3), FK(KB_SHIFT | KB_CTRL, 4),
    FK(KB_SHIFT | KB_CTRL, 5), FK(KB_SHIFT | KB_CTRL, 6),
    FK(KB_SHIFT | KB_CTRL, 7), FK(KB_SHIFT | KB_CTRL, 8),
    FK(KB_SHIFT | KB_CTRL, 9), FK(KB_SHIFT | KB_CTRL, 10),
    FK(KB_SHIFT | KB_CTRL, 11), FK(KB_SHIFT | KB_CTRL, 12),
    FK(KB_SHIFT | KB_ALT, 1), FK(KB_SHIFT | KB_ALT, 2),
    FK(KB_SHIFT | KB_ALT, 3), FK(KB_SHIFT | KB_ALT, 4),
    FK(KB_SHIFT | KB_ALT, 5), FK(KB_SHIFT | KB_ALT, 6),
    FK(KB_SHIFT | KB_ALT, 7), FK(KB_SHIFT | KB_ALT, 8),
    FK(KB_SHIFT | KB_ALT, 9), FK(KB_SHIFT | KB_ALT, 10),
    FK(KB_SHIFT | KB_ALT, 11), FK(KB_SHIFT | KB_ALT, 12), END_OF_LIST};

/* The console passes only the plain function keys. */
static const KeySpec spare_console[] = {
    FK(0, 10), FK(0, 11), FK(0, 2), FK(0, 3), FK(0, 4), FK(0, 5), FK(0, 6),
    FK(0, 7), FK(0, 8), FK(0, 9), END_OF_LIST};

typedef struct {
    const char *name;
    const char *label;
    const KeySpec *taken;
    const KeySpec *spare;
} Env;

static const Env envs[KB_ENV_NAMES] = {
    {"none", "None: every key as shipped", taken_none, spare_desktop},
    {"gnome", "GNOME: Alt-F1, 2, 4 to 8 and 10 are kept", taken_gnome,
     spare_desktop},
    {"xfce", "Xfce: all Ctrl-F keys and most Alt-F keys are kept", taken_xfce,
     spare_desktop},
    {"kde", "KDE: Alt-F2 to 4 and Ctrl-F1 to 4, 7, 9, 10, 12 are kept",
     taken_kde, spare_desktop},
    {"console", "Linux console: only the plain function keys arrive",
     taken_console, spare_console}};


static int
in_list(const KeySpec *list, KeySpec k)
{
    for (int i = 0; list[i].n != 0; i++) {
        if (keyspec_equal(list[i], k) != 0) {
            return 1;
        }
    }

    return 0;
}


int
kb_env_count(void)
{
    return KB_ENV_NAMES;
}


const char *
kb_env_name(int i)
{
    return i >= 0 && i < KB_ENV_NAMES ? envs[i].name : "";
}


const char *
kb_env_label(int i)
{
    return i >= 0 && i < KB_ENV_NAMES ? envs[i].label : "";
}


int
kb_env_find(const char *name)
{
    for (int i = 0; i < KB_ENV_NAMES; i++) {
        if (strcmp(envs[i].name, name) == 0) {
            return i;
        }
    }

    return -1;
}


/* Whether the text holds the word, in capitals or not. */
static int
has_word(const char *text, const char *word)
{
    size_t n = strlen(word);

    for (const char *p = text; *p != '\0'; p++) {
        size_t i = 0;

        while (i < n && p[i] != '\0' &&
               toupper((unsigned char) p[i]) == word[i]) {
            i++;
        }

        if (i == n) {
            return 1;
        }
    }

    return 0;
}


const char *
kb_env_detect(const char *term, const char *desktop)
{
    if (term != NULL && strcmp(term, "linux") == 0) {
        return "console";
    }

    if (desktop != NULL) {
        if (has_word(desktop, "XFCE") != 0) {
            return "xfce";
        }

        if (has_word(desktop, "GNOME") != 0) {
            return "gnome";
        }

        if (has_word(desktop, "KDE") != 0) {
            return "kde";
        }
    }

    return "none";
}


/*
 * The work of kb_env_apply.  The keys of avoid (that end with an entry whose
 * key is 0) are never picked: they are the keys that the person has chosen.
 */
static int
env_apply(KeyBinds *kb, const char *name, const char *term,
          const char *desktop, const KeySpec *avoid)
{
    const char *want = strcmp(name, "auto") == 0 ?
                           kb_env_detect(term, desktop) :
                           name;
    int e = kb_env_find(want);
    int moved = 0;

    if (e < 0) {
        return 0;
    }

    snprintf(kb->env_used, sizeof kb->env_used, "%s", envs[e].name);

    for (int i = 0; i < kb->ncmd; i++) {
        if (kb->how[i] != KB_DEFAULT || kb->cmd[i].fixed == KB_FIXED_KEY ||
            in_list(envs[e].taken, kb->key[i]) == 0) {
            continue;
        }

        KeySpec none = {0, 0};
        KeySpec pick = none;

        for (int s = 0; envs[e].spare[s].n != 0; s++) {
            KeySpec c = envs[e].spare[s];

            if (in_list(envs[e].taken, c) == 0 && kb_reserved(c) == NULL &&
                kb_find_key(kb, c) < 0 && in_list(avoid, c) == 0) {
                pick = c;

                break;
            }
        }

        if (pick.n == 0 && kb->cmd[i].fixed == KB_KEEPS_KEY) {
            continue;
        }

        kb->key[i] = pick;
        kb->how[i] = KB_ENV;
        moved++;
    }

    return moved;
}


int
kb_env_apply(KeyBinds *kb, const char *name, const char *term,
             const char *desktop)
{
    static const KeySpec nothing[] = {END_OF_LIST};

    return env_apply(kb, name, term, desktop, nothing);
}


/* ------------------------------------------------------------- file */
static void
report(KbError err, void *ctx, int line, const char *msg)
{
    if (err != NULL) {
        err(ctx, line, msg);
    }
}


/* Cuts the blanks at both ends of a line, and the end of line. */
static char *
trim(char *s)
{
    while (*s == ' ' || *s == '\t') {
        s++;
    }

    size_t n = strlen(s);

    while (n > 0 && (s[n - 1] == ' ' || s[n - 1] == '\t' || s[n - 1] == '\n' ||
                     s[n - 1] == '\r')) {
        s[--n] = '\0';
    }

    return s;
}


/* A line of the file: a name, an equals sign and a value. */
static int
split_line(char *line, char **name, char **value)
{
    char *eq = strchr(line, '=');

    if (eq == NULL) {
        return -1;
    }

    *eq = '\0';
    *name = trim(line);
    *value = trim(eq + 1);

    return (*name)[0] != '\0' && (*value)[0] != '\0' ? 0 : -1;
}


typedef struct {
    int line;
    char name[40];
    char value[40];
} Entry;

enum {
    KB_MAXLINES = 256
};


int
kb_load(KeyBinds *kb, const char *path, const char *term, const char *desktop,
        KbError err, void *ctx)
{
    FILE *f = fopen(path, "r");
    char buf[200];
    char msg[160];
    Entry list[KB_MAXLINES];
    KeySpec chosen[KB_MAXLINES + 1];
    int nchosen = 0;
    int nlist = 0;
    int lineno = 0;
    int version = 0;
    char envname[16] = "auto";
    int rc = 0;

    if (f == NULL) {
        kb_env_apply(kb, "auto", term, desktop);

        return errno == ENOENT ? 1 : -1;
    }

    while (fgets(buf, sizeof buf, f) != NULL) {
        char *line = trim(buf);
        char *name;
        char *value;

        lineno++;

        if (line[0] == '\0' || line[0] == '#') {
            continue;
        }

        if (version == 0) {
            if (strncmp(line, KB_VERSION_WORD " ", strlen(KB_VERSION_WORD) + 1)
                    != 0 ||
                atoi(line + strlen(KB_VERSION_WORD) + 1) != KB_VERSION) {
                snprintf(msg, sizeof msg,
                         "the first line must be \"%s %d\", the file is not "
                         "used",
                         KB_VERSION_WORD, KB_VERSION);
                report(err, ctx, lineno, msg);
                rc = -1;

                break;
            }

            version = KB_VERSION;

            continue;
        }

        if (split_line(line, &name, &value) != 0) {
            report(err, ctx, lineno, "the line is not \"name = value\"");

            continue;
        }

        if (strcmp(name, "environment") == 0) {
            if (strcmp(value, "auto") != 0 && kb_env_find(value) < 0) {
                snprintf(msg, sizeof msg, "the environment %.20s is not one of "
                                          "auto, none, gnome, xfce, kde, "
                                          "console",
                         value);
                report(err, ctx, lineno, msg);
            } else {
                snprintf(envname, sizeof envname, "%s", value);
            }

            continue;
        }

        if (nlist < KB_MAXLINES && strlen(name) < sizeof list[0].name &&
            strlen(value) < sizeof list[0].value) {
            list[nlist].line = lineno;
            snprintf(list[nlist].name, sizeof list[nlist].name, "%s", name);
            snprintf(list[nlist].value, sizeof list[nlist].value, "%s", value);
            nlist++;
        } else {
            report(err, ctx, lineno, "the line is too long or too many lines");
        }
    }

    fclose(f);

    if (rc != 0) {
        kb_env_apply(kb, "auto", term, desktop);

        return rc;
    }

    snprintf(kb->env, sizeof kb->env, "%s", envname);

    /* The keys that the person chose are not given to a moved command. */
    for (int i = 0; i < nlist; i++) {
        KeySpec k = {0, 0};

        if (nchosen < KB_MAXLINES && keyspec_parse(list[i].value, &k) == 0) {
            chosen[nchosen++] = k;
        }
    }

    chosen[nchosen].mods = 0;
    chosen[nchosen].n = 0;
    env_apply(kb, envname, term, desktop, chosen);

    /* The lines that take a key away come first, then those that give one. */
    for (int pass = 0; pass < 2; pass++) {
        for (int i = 0; i < nlist; i++) {
            int none = strcmp(list[i].value, "none") == 0;
            int c = kb_find_cmd(kb, list[i].name);
            KeySpec k = {0, 0};
            int other = -1;
            int r;

            if ((pass == 0) != (none != 0)) {
                continue;
            }

            if (c < 0) {
                snprintf(msg, sizeof msg, "the command %.30s is not known",
                         list[i].name);
                report(err, ctx, list[i].line, msg);

                continue;
            }

            if (none == 0 && keyspec_parse(list[i].value, &k) != 0) {
                snprintf(msg, sizeof msg, "%.30s is not a function key such as "
                                          "F5 or Ctrl-F9",
                         list[i].value);
                report(err, ctx, list[i].line, msg);

                continue;
            }

            if (none != 0) {
                if (kb->cmd[c].fixed != 0) {
                    report(err, ctx, list[i].line,
                           "this command keeps its key");
                } else {
                    kb->key[c].mods = 0;
                    kb->key[c].n = 0;
                    kb->how[c] = KB_USER;
                }

                continue;
            }

            r = kb_assign(kb, c, k, 0, &other);

            if (r == KB_CONFLICT || (r == KB_RESERVED && other >= 0)) {
                snprintf(msg, sizeof msg,
                         "the key %.20s is the key of %.30s, the line is "
                         "not used",
                         list[i].value, kb->cmd[other].id);
                report(err, ctx, list[i].line, msg);
            } else if (r != KB_OK) {
                snprintf(msg, sizeof msg, "%.60s, the line is not used",
                         r == KB_FIXED ? "this command keeps its key" :
                                         kb_reserved(k));
                report(err, ctx, list[i].line, msg);
            }
        }
    }

    return 0;
}


int
kb_save(const KeyBinds *kb, const char *path, char *err, size_t cap)
{
    char tmp[600];
    int fd;
    FILE *f;

    snprintf(tmp, sizeof tmp, "%s.%d", path, getpid());
    fd = open(tmp, O_WRONLY | O_CREAT | O_EXCL, 0600);
    f = fd >= 0 ? fdopen(fd, "w") : NULL;

    if (f == NULL) {
        snprintf(err, cap, "Cannot write %.200s: %.100s", tmp, strerror(errno));

        if (fd >= 0) {
            close(fd);
        }

        return -1;
    }

    fprintf(f, "# The keys of the commands of Strata (Tools, Keys).\n");
    fprintf(f, "# One line to a command: its name, an equals sign, its key.\n");
    fprintf(f, "%s %d\n", KB_VERSION_WORD, KB_VERSION);
    fprintf(f, "environment = %s\n", kb->env);

    for (int i = 0; i < kb->ncmd; i++) {
        char key[24];

        if (kb->how[i] != KB_USER) {
            continue;
        }

        keyspec_name(kb->key[i], key, sizeof key);
        fprintf(f, "%s = %s\n", kb->cmd[i].id, key);
    }

    if (fclose(f) != 0 || rename(tmp, path) != 0) {
        snprintf(err, cap, "Cannot write %.200s: %.100s", path,
                 strerror(errno));
        unlink(tmp);

        return -1;
    }

    return 0;
}


int
kb_set_env(KeyBinds *kb, const char *name, const char *term,
           const char *desktop)
{
    KeySpec saved[KB_MAXCMD];
    KeySpec chosen[KB_MAXCMD + 1];
    unsigned char how[KB_MAXCMD];
    int nchosen = 0;
    int moved;

    if (strcmp(name, "auto") != 0 && kb_env_find(name) < 0) {
        return -1;
    }

    memcpy(saved, kb->key, sizeof saved);
    memcpy(how, kb->how, sizeof how);

    for (int i = 0; i < kb->ncmd; i++) {
        if (how[i] == KB_USER && saved[i].n > 0) {
            chosen[nchosen++] = saved[i];
        }
    }

    chosen[nchosen].mods = 0;
    chosen[nchosen].n = 0;
    kb_init(kb, kb->cmd, kb->ncmd);
    snprintf(kb->env, sizeof kb->env, "%s", name);
    moved = env_apply(kb, name, term, desktop, chosen);

    /* The assignments of the person: those that no longer fit are dropped. */
    for (int pass = 0; pass < 2; pass++) {
        for (int i = 0; i < kb->ncmd; i++) {
            int none = saved[i].n == 0;

            if (how[i] != KB_USER || (pass == 0) != (none != 0)) {
                continue;
            }

            if (none != 0) {
                kb->key[i].mods = 0;
                kb->key[i].n = 0;
                kb->how[i] = KB_USER;
            } else {
                (void) kb_assign(kb, i, saved[i], 0, NULL);
            }
        }
    }

    return moved;
}
