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
 * keybind.h - the function keys of the commands of the Editor, and the
 * changes that a person or an environment makes to them (worklist W28).
 *
 * A command has one function key, the key that ships with it.  Some
 * environments keep some function keys for themselves (a window manager, a
 * terminal, the Linux console), and the person may want another key anyway.
 * Two things change the key of a command:
 *
 *   an environment (gnome, xfce, kde, console), whose table names the keys
 *   that never arrive: the commands on those keys get the first free key of
 *   a fixed list;
 *
 *   an assignment of the person (Tools, Keys, Assign), which is kept in the
 *   file keys of the settings directory.
 *
 * The module holds nothing of the screen or of the keys that the terminal
 * decodes.  It is a table of commands, a table of keys, and the file.  See
 * docs/KEY-ASSIGN.txt for the rules and the format of the file.
 */
#ifndef KEYBIND_H
#define KEYBIND_H
#include <stddef.h>

/* The modifiers of a key. */
enum {
    KB_SHIFT = 1,
    KB_CTRL = 2,
    KB_ALT = 4
};

/* A function key with its modifiers; n is 1 to 12, and 0 is no key. */
typedef struct {
    int mods;
    int n;
} KeySpec;

/* The most commands that the table can hold. */
enum {
    KB_MAXCMD = 48
};

/* How much a command may be changed: KeyCmd.fixed. */
enum {
    KB_FREE = 0,  /* the key may be changed and taken away */
    KB_FIXED_KEY = 1, /* the key is reserved: no change at all */
    KB_KEEPS_KEY = 2  /* the key may be changed but never taken away */
};

/* A command: its name in the file, its key as shipped, and how fixed it is. */
typedef struct {
    const char *id;
    KeySpec def;
    int fixed;
} KeyCmd;

/* How the key of a command came to be what it is. */
enum {
    KB_DEFAULT = 0,
    KB_ENV = 1,
    KB_USER = 2
};

typedef struct {
    const KeyCmd *cmd;
    int ncmd;
    KeySpec key[KB_MAXCMD]; /* the key that runs the command now */
    unsigned char how[KB_MAXCMD];
    char env[16]; /* the environment of the file: auto, none, xfce ... */
    char env_used[16]; /* the environment that was applied: none, xfce ... */
} KeyBinds;

/* The results of kb_assign. */
enum {
    KB_OK = 0,
    KB_RESERVED = -1,
    KB_CONFLICT = -2,
    KB_FIXED = -3,
    KB_NOT_ASSIGNED = -4
};

/* The number of environments in the table. */
enum {
    KB_ENV_NAMES = 5
};


/* Reads a key such as F5, Ctrl-F9 or Alt-Shift-F2; 0 if it is one. */
int
keyspec_parse(const char *text, KeySpec *out);


/* Writes the name of a key in the form that keyspec_parse reads. */
void
keyspec_name(KeySpec k, char *out, size_t cap);


int
keyspec_equal(KeySpec a, KeySpec b);


/* Makes the table: every command has its key as shipped. */
void
kb_init(KeyBinds *kb, const KeyCmd *cmd, int n);


/* The number of the command with this name, or -1. */
int
kb_find_cmd(const KeyBinds *kb, const char *id);


/* The number of the command that runs on this key, or -1. */
int
kb_find_key(const KeyBinds *kb, KeySpec k);


/* The words that say why the key cannot be given to a command, or NULL. */
const char *
kb_reserved(KeySpec k);


/*
 * Gives the key to the command.  A key that is the key of another command
 * is refused with KB_CONFLICT and the number of that command in *other;
 * with force the other command has no key afterwards.
 */
int
kb_assign(KeyBinds *kb, int cmd, KeySpec k, int force, int *other);


/*
 * Takes the assignment of the person back.  Returns KB_NOT_ASSIGNED when the
 * command has none, KB_CONFLICT when the key as shipped is the key of another
 * command now (its number is in *other), KB_OK otherwise.
 */
int
kb_unassign(KeyBinds *kb, int cmd, int *other);


/* The environments, by number: none, gnome, xfce, kde, console. */
int
kb_env_count(void);


const char *
kb_env_name(int i);


const char *
kb_env_label(int i);


/* The number of the environment with this name, or -1. */
int
kb_env_find(const char *name);


/*
 * The name of the environment that a terminal and a desktop make: console
 * for TERM linux, xfce, gnome or kde for the words of XDG_CURRENT_DESKTOP,
 * else none.  Either argument may be NULL.
 */
const char *
kb_env_detect(const char *term, const char *desktop);


/*
 * Applies an environment (a name of the table, or auto, which detects):
 * every command whose key it takes gets the first free key of its list, or
 * no key.  Only commands that have their key as shipped are moved.  Returns
 * the number of commands that were moved.
 */
int
kb_env_apply(KeyBinds *kb, const char *name, const char *term,
             const char *desktop);


/* The errors of reading the file: the line number and the words. */
typedef void (*KbError)(void *ctx, int line, const char *msg);


/*
 * Reads the file at path: the environment first, then the assignments.  A
 * line that is wrong is reported through err and ignored.  Returns 0 when
 * the file was read, 1 when there is no file, and -1 when it cannot be used
 * (not a file of this version): the table is then as kb_init made it, with
 * the environment of auto applied.
 */
int
kb_load(KeyBinds *kb, const char *path, const char *term, const char *desktop,
        KbError err, void *ctx);


/* Writes the file.  Returns 0, or -1 with the words in err. */
int
kb_save(const KeyBinds *kb, const char *path, char *err, size_t cap);


/*
 * Changes the environment of the file (auto or a name of the table): the
 * table is made again, the environment is applied, and the assignments of
 * the person are made again over it, those that are no longer possible being
 * dropped.  Returns the number of commands that the environment moved, or -1
 * when the name is not one.
 */
int
kb_set_env(KeyBinds *kb, const char *name, const char *term,
           const char *desktop);
#endif
