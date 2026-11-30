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
 * keybindtest - the table of the keys of the commands (src/keybind.c): how
 * a key is read and named, which keys are reserved, what an assignment does
 * with a key that is in use, what an environment moves, and the file of the
 * assignments (a round trip, and every kind of damaged line).  Prints "ok"
 * or "FAIL" for each check; the status is the number that failed.
 */
#include "../src/keybind.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int failures;

static void
check(const char *what, int ok)
{
    printf("%s  %s\n", ok != 0 ? "ok  " : "FAIL", what);

    if (ok == 0) {
        failures++;
    }
}


/* A table like that of the Editor, with the same keys for the same names. */
static const KeyCmd table[] = {
    {"help", {0, 1}, KB_FIXED_KEY},
    {"split", {0, 2}, KB_FREE},
    {"copy", {0, 3}, KB_FREE},
    {"cut", {0, 4}, KB_FREE},
    {"paste", {0, 5}, KB_FREE},
    {"format", {0, 6}, KB_FREE},
    {"move", {0, 7}, KB_FREE},
    {"table", {0, 8}, KB_FREE},
    {"search", {0, 9}, KB_FREE},
    {"menu", {0, 12}, KB_FIXED_KEY},
    {"learn", {KB_CTRL, 1}, KB_KEEPS_KEY},
    {"math", {KB_CTRL, 2}, KB_FREE},
    {"case", {KB_CTRL, 6}, KB_FREE},
    {"undo", {KB_CTRL, 10}, KB_FREE},
    {"append", {KB_ALT, 2}, KB_FREE},
    {"delete", {KB_ALT, 4}, KB_FREE},
    {"overtype", {KB_ALT, 5}, KB_FREE},
    {"go-to", {KB_ALT, 7}, KB_FREE},
    {"keys", {KB_SHIFT, 1}, KB_FREE},
    {"prev-comment", {KB_SHIFT, 7}, KB_FREE}};

#define NCMD ((int) (sizeof table / sizeof table[0]))

static KeySpec
key(const char *text)
{
    KeySpec k = {0, 0};

    if (keyspec_parse(text, &k) != 0) {
        k.n = -1;
    }

    return k;
}


static int
name_is(KeySpec k, const char *want)
{
    char buf[40];

    keyspec_name(k, buf, sizeof buf);

    return strcmp(buf, want) == 0;
}


static void
test_keys(void)
{
    static const char *const good[] = {"F5", "Ctrl-F9", "Alt-F2", "Shift-F8",
                                       "Ctrl-Shift-F3", "Alt-Shift-F12"};
    static const char *const bad[] = {
        "F13", "F0",      "F05", "Ctrl-", "Ctrl-Ctrl-F1", "Shift", "x",
        "",    "Ctrl F1", "F",   "F1x",   "-F1",          "F1-",   "Meta-F1"};
    KeySpec k;

    for (size_t i = 0; i < sizeof good / sizeof good[0]; i++) {
        char what[80];

        snprintf(what, sizeof what, "%s is a key and keeps its name", good[i]);
        check(what, keyspec_parse(good[i], &k) == 0 && name_is(k, good[i]));
    }

    check("ctrl-f9 in small letters is Ctrl-F9",
          keyspec_parse("ctrl-f9", &k) == 0 && name_is(k, "Ctrl-F9"));
    check("Shift-Ctrl-F3 in another order is Ctrl-Shift-F3",
          keyspec_parse("Shift-Ctrl-F3", &k) == 0 &&
              name_is(k, "Ctrl-Shift-F3"));
    check("a key with blanks around it is read",
          keyspec_parse("  Alt-F4 \n", &k) == 0 && name_is(k, "Alt-F4"));

    for (size_t i = 0; i < sizeof bad / sizeof bad[0]; i++) {
        char what[80];

        snprintf(what, sizeof what, "\"%s\" is not a key", bad[i]);
        check(what, keyspec_parse(bad[i], &k) != 0);
    }

    check("no key is named none", name_is((KeySpec) {0, 0}, "none"));
    check("F1 is reserved", kb_reserved(key("F1")) != NULL);
    check("F12 is reserved", kb_reserved(key("F12")) != NULL);
    check("Ctrl-Alt-F3 is reserved", kb_reserved(key("Ctrl-Alt-F3")) != NULL);
    check("Ctrl-F1 and Shift-F12 are not reserved",
          kb_reserved(key("Ctrl-F1")) == NULL &&
              kb_reserved(key("Shift-F12")) == NULL);
}


static void
test_assign(void)
{
    KeyBinds kb;
    int other = -1;
    int learn;
    int split;
    int copy;

    kb_init(&kb, table, NCMD);
    learn = kb_find_cmd(&kb, "learn");
    split = kb_find_cmd(&kb, "split");
    copy = kb_find_cmd(&kb, "copy");

    check("a command is found by its name",
          learn >= 0 && kb_find_cmd(&kb, "nothing") < 0);
    check("the key of Learn is not taken, even with force: it ends a "
          "recording",
          kb_assign(&kb, copy, key("Ctrl-F1"), 1, &other) == KB_RESERVED &&
              other == learn && kb.key[learn].n == 1 && kb.key[copy].n == 3);
    check("the key of Help is not taken either",
          kb_assign(&kb, copy, key("F1"), 1, &other) == KB_RESERVED);
    check("the keys are as shipped",
          kb_find_key(&kb, key("Ctrl-F1")) == learn &&
              kb_find_key(&kb, key("F2")) == split);
    check("a free key is given",
          kb_assign(&kb, learn, key("Shift-F2"), 0, &other) == KB_OK);
    check("the command has the new key",
          kb_find_key(&kb, key("Shift-F2")) == learn &&
              kb_find_key(&kb, key("Ctrl-F1")) < 0);
    check("the key counts as set by the person", kb.how[learn] == KB_USER);
    check("a key of another command is refused",
          kb_assign(&kb, learn, key("F2"), 0, &other) == KB_CONFLICT &&
              other == split && kb_find_key(&kb, key("Shift-F2")) == learn);
    check("with force the other command has no key",
          kb_assign(&kb, learn, key("F2"), 1, &other) == KB_OK &&
              kb_find_key(&kb, key("F2")) == learn && kb.key[split].n == 0 &&
              kb.how[split] == KB_USER);
    check("a reserved key is refused",
          kb_assign(&kb, copy, key("F12"), 0, &other) == KB_RESERVED &&
              kb_assign(&kb, copy, key("F1"), 1, &other) == KB_RESERVED);
    check("a fixed command is refused",
          kb_assign(&kb, kb_find_cmd(&kb, "help"), key("F5"), 0, &other) ==
              KB_FIXED);
    check("a reserved key is refused with force too",
          kb_assign(&kb, copy, key("Ctrl-Alt-F2"), 1, &other) == KB_RESERVED);
    check("the default key given again is no assignment",
          kb_assign(&kb, copy, key("F3"), 0, &other) == KB_OK &&
              kb.how[copy] == KB_DEFAULT);
    check("a command without an assignment cannot be unassigned",
          kb_unassign(&kb, copy, &other) == KB_NOT_ASSIGNED);
    check("an unassigned key goes back only while it is free",
          kb_unassign(&kb, split, &other) == KB_CONFLICT && other == learn);
    check("the key as shipped is kept by the other command",
          kb_find_key(&kb, key("F2")) == learn);
    check("Learn gets its own key back and Split can follow",
          kb_assign(&kb, learn, key("Ctrl-F1"), 0, &other) == KB_OK &&
              kb_unassign(&kb, split, &other) == KB_OK &&
              kb_find_key(&kb, key("F2")) == split &&
              kb.how[split] == KB_DEFAULT);
}


static void
test_environments(void)
{
    KeyBinds kb;
    int moved;

    check("the environments are five",
          kb_env_count() == 5 && kb_env_find("xfce") == 2 &&
              kb_env_find("windows") < 0);
    check("TERM linux is the console",
          strcmp(kb_env_detect("linux", "XFCE"), "console") == 0);
    check("XDG_CURRENT_DESKTOP XFCE is xfce",
          strcmp(kb_env_detect("xterm", "XFCE"), "xfce") == 0);
    check("ubuntu:GNOME is gnome",
          strcmp(kb_env_detect("xterm", "ubuntu:GNOME"), "gnome") == 0);
    check("KDE is kde", strcmp(kb_env_detect(NULL, "KDE"), "kde") == 0);
    check("nothing known is none",
          strcmp(kb_env_detect("xterm", NULL), "none") == 0 &&
              strcmp(kb_env_detect(NULL, "LXQt"), "none") == 0);

    kb_init(&kb, table, NCMD);
    moved = kb_env_apply(&kb, "none", NULL, NULL);
    check("the environment none moves nothing", moved == 0);

    kb_init(&kb, table, NCMD);
    moved = kb_env_apply(&kb, "gnome", NULL, NULL);
    check("gnome moves Append, Delete, Overtype and Go To", moved == 4);
    check("Append is on Alt-F11 and Delete on Shift-F2",
          kb_find_key(&kb, key("Alt-F11")) == kb_find_cmd(&kb, "append") &&
              kb_find_key(&kb, key("Shift-F2")) ==
                  kb_find_cmd(&kb, "delete"));
    check("a key that arrives stays where it is",
          kb_find_key(&kb, key("Ctrl-F1")) == kb_find_cmd(&kb, "learn") &&
              kb_find_key(&kb, key("F2")) == kb_find_cmd(&kb, "split"));
    check("the moved commands are marked as moved by the environment",
          kb.how[kb_find_cmd(&kb, "append")] == KB_ENV &&
              kb.how[kb_find_cmd(&kb, "learn")] == KB_DEFAULT);

    kb_init(&kb, table, NCMD);
    moved = kb_env_apply(&kb, "xfce", NULL, NULL);
    check("xfce moves the Ctrl keys and the Alt keys it keeps", moved == 7);
    check("in xfce Alt-F11 is not used, as xfce keeps it",
          kb_find_key(&kb, key("Alt-F11")) < 0);
    check("in xfce Learn is on Shift-F2",
          kb_find_key(&kb, key("Shift-F2")) == kb_find_cmd(&kb, "learn"));
    check("no command is on a key that xfce keeps",
          kb_find_key(&kb, key("Ctrl-F6")) < 0 &&
              kb_find_key(&kb, key("Alt-F7")) < 0);

    kb_init(&kb, table, NCMD);
    moved = kb_env_apply(&kb, "console", NULL, NULL);
    check("the console moves everything on Ctrl, Alt and Shift keys",
          moved == 10);
    check("the first two get the free plain keys F10 and F11",
          kb_find_key(&kb, key("F10")) == kb_find_cmd(&kb, "learn") &&
              kb_find_key(&kb, key("F11")) == kb_find_cmd(&kb, "math"));
    check("the others have no key and can still be reached by the menu",
          kb.key[kb_find_cmd(&kb, "case")].n == 0 &&
              kb.key[kb_find_cmd(&kb, "go-to")].n == 0 &&
              kb.key[kb_find_cmd(&kb, "split")].n == 2);

    kb_init(&kb, table, NCMD);
    moved = kb_env_apply(&kb, "auto", "xterm", "KDE");
    check("auto takes the environment that is found",
          moved == 5 && strcmp(kb.env_used, "kde") == 0);
}


static int errors;
static int last_line;
static char last_msg[200];

static void
note(void *ctx, int line, const char *msg)
{
    (void) ctx;
    errors++;
    last_line = line;
    snprintf(last_msg, sizeof last_msg, "%s", msg);
}


static void
write_file(const char *path, const char *text)
{
    FILE *f = fopen(path, "w");

    if (f != NULL) {
        fputs(text, f);
        fclose(f);
    }
}


static void
test_file(const char *dir)
{
    char path[400];
    char err[200];
    KeyBinds a;
    KeyBinds b;
    int other = -1;
    int r;

    snprintf(path, sizeof path, "%s/keys", dir);
    unlink(path);
    kb_init(&a, table, NCMD);
    errors = 0;
    r = kb_load(&a, path, NULL, NULL, note, NULL);
    check("no file is no error", r == 1 && errors == 0);

    check("assignments are made",
          kb_assign(&a, kb_find_cmd(&a, "learn"), key("Alt-Shift-F3"), 0,
                    &other) == KB_OK &&
              kb_assign(&a, kb_find_cmd(&a, "case"), key("F2"), 1, &other) ==
                  KB_OK);
    check("the file is written", kb_save(&a, path, err, sizeof err) == 0);

    kb_init(&b, table, NCMD);
    errors = 0;
    r = kb_load(&b, path, NULL, NULL, note, NULL);
    check("the file is read without error", r == 0 && errors == 0);
    check("the keys come back as they were",
          memcmp(a.key, b.key, sizeof a.key) == 0 &&
              memcmp(a.how, b.how, sizeof a.how) == 0);
    check("Split, which lost F2, has no key and it comes back as none",
          b.key[kb_find_cmd(&b, "split")].n == 0 &&
              b.how[kb_find_cmd(&b, "split")] == KB_USER);

    write_file(path, "# a comment\nstrata-keys 1\nenvironment = xfce\n"
                     "learn = Shift-F12\n");
    kb_init(&b, table, NCMD);
    errors = 0;
    r = kb_load(&b, path, NULL, NULL, note, NULL);
    check("the environment line applies the environment and the assignment "
          "wins",
          r == 0 && errors == 0 && strcmp(b.env_used, "xfce") == 0 &&
              kb_find_key(&b, key("Shift-F12")) == kb_find_cmd(&b, "learn"));
    check("the environment is kept in the table for the next save",
          strcmp(b.env, "xfce") == 0);

    write_file(path, "strata-keys 1\nlearn Ctrl-F5\n");
    kb_init(&b, table, NCMD);
    errors = 0;
    r = kb_load(&b, path, NULL, NULL, note, NULL);
    check("a line without an equals sign is reported and ignored",
          r == 0 && errors == 1 && last_line == 2 &&
              kb_find_key(&b, key("Ctrl-F1")) == kb_find_cmd(&b, "learn"));

    write_file(path, "strata-keys 1\nnothing = F5\nlearn = F99\n"
                     "learn = Ctrl-Alt-F4\ncase = F2\nlearn = none\n");
    kb_init(&b, table, NCMD);
    errors = 0;
    r = kb_load(&b, path, NULL, NULL, note, NULL);
    check("an unknown command, a wrong key, a reserved key, a conflict and "
          "a command that keeps its key are reported",
          r == 0 && errors == 5);
    check("the conflict is reported with the other command",
          strstr(last_msg, "keeps its key") != NULL ||
              strstr(last_msg, "split") != NULL);
    check("the table is sound: Learn still has its key",
          kb_find_key(&b, key("Ctrl-F1")) == kb_find_cmd(&b, "learn"));

    write_file(path, "strata-keys 1\ncase = F2\n");
    kb_init(&b, table, NCMD);
    errors = 0;
    r = kb_load(&b, path, NULL, NULL, note, NULL);
    check("a key that another command has is a conflict, reported with it",
          r == 0 && errors == 1 && strstr(last_msg, "split") != NULL);

    write_file(path, "strata-keys 1\nenvironment = windows\n");
    kb_init(&b, table, NCMD);
    errors = 0;
    r = kb_load(&b, path, NULL, NULL, note, NULL);
    check("an unknown environment is reported and auto stays",
          r == 0 && errors == 1 && strcmp(b.env, "auto") == 0);

    write_file(path, "learn = F5\n");
    kb_init(&b, table, NCMD);
    errors = 0;
    r = kb_load(&b, path, NULL, NULL, note, NULL);
    check("a file without the version line is not used",
          r == -1 && errors == 1 &&
              kb_find_key(&b, key("Ctrl-F1")) == kb_find_cmd(&b, "learn"));

    write_file(path, "strata-keys 2\nlearn = F5\n");
    kb_init(&b, table, NCMD);
    errors = 0;
    r = kb_load(&b, path, NULL, NULL, note, NULL);
    check("a file of a newer version is not used", r == -1 && errors == 1);

    write_file(path, "strata-keys 1\nsplit = none\ncase = F2\n");
    kb_init(&b, table, NCMD);
    errors = 0;
    r = kb_load(&b, path, NULL, NULL, note, NULL);
    check("a line that takes a key away works before a line that gives it",
          r == 0 && errors == 0 &&
              kb_find_key(&b, key("F2")) == kb_find_cmd(&b, "case") &&
              b.key[kb_find_cmd(&b, "split")].n == 0);

    write_file(path, "strata-keys 1\ncase = Shift-F5\nmath = Shift-F5\n");
    kb_init(&b, table, NCMD);
    errors = 0;
    r = kb_load(&b, path, NULL, NULL, note, NULL);
    check("two lines with the same key: the first one wins",
          r == 0 && errors == 1 &&
              kb_find_key(&b, key("Shift-F5")) == kb_find_cmd(&b, "case"));
    unlink(path);
}


static void
test_set_env(void)
{
    KeyBinds kb;
    int other = -1;
    int moved;

    kb_init(&kb, table, NCMD);
    kb_assign(&kb, kb_find_cmd(&kb, "split"), key("Shift-F2"), 0, &other);
    moved = kb_set_env(&kb, "xfce", NULL, NULL);
    check("a change of environment keeps the assignment of the person",
          kb_find_key(&kb, key("Shift-F2")) == kb_find_cmd(&kb, "split"));
    check("the environment takes its keys, and the next spare key is used",
          moved >= 7 &&
              kb_find_key(&kb, key("Shift-F3")) == kb_find_cmd(&kb, "learn"));
    moved = kb_set_env(&kb, "none", NULL, NULL);
    check("the environment none gives the keys as shipped back",
          moved == 0 &&
              kb_find_key(&kb, key("Ctrl-F1")) == kb_find_cmd(&kb, "learn"));
    check("a name that is not one is refused",
          kb_set_env(&kb, "windows", NULL, NULL) == -1);
}


int
main(int argc, char **argv)
{
    const char *dir = argc > 1 ? argv[1] : "/tmp";

    test_keys();
    test_assign();
    test_environments();
    test_file(dir);
    test_set_env();
    printf("keybindtest: %d failure(s)\n", failures);

    return failures;
}
