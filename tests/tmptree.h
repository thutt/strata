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
 * A tree of files that a test made in the directory for temporary files is
 * removed with tmptree_remove, so that no test leaves anything behind.
 */
#ifndef TMPTREE_H
#define TMPTREE_H

#include <ftw.h>
#include <stdio.h>
#include <sys/stat.h>

/* Removes one entry of the tree; the walk is depth first, so the entries of
   a folder come before the folder. */
static int
tmptree_entry(const char *path, const struct stat *sb, int flag,
              struct FTW *ftwbuf)
{
    if (sb == NULL || ftwbuf == NULL || flag == FTW_NS) {
        return 1;
    }

    return remove(path);
}


/* Removes the folder dir and everything below it.  Returns 0, or not 0 when
   something was not removed. */
static int
tmptree_remove(const char *dir)
{
    return nftw(dir, tmptree_entry, 16, FTW_DEPTH | FTW_PHYS);
}

#endif
