# Copyright (c) 2026 Logic Magicians Software
#
# Strata is free software: you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free
# Software Foundation, either version 3 of the License, or (at your option)
# any later version.
#
# Strata is distributed in the hope that it will be useful, but WITHOUT ANY
# WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
# FOR A PARTICULAR PURPOSE.  See the GNU General Public License for more
# details.
#
# You should have received a copy of the GNU General Public License along
# with Strata.  If not, see <https://www.gnu.org/licenses/>.

# What the Makefiles need to know of OpenBSD.  X11 is part of the system
# below /usr/X11R6 and the packages are below /usr/local; the compiler
# searches neither.

# The feature macros of every compilation: none, so that every declaration of
# the system is visible.
PLATFORM_CPPFLAGS = -isystem /usr/local/include \
                    -isystem /usr/X11R6/include

# The list of what Strata can use, relative to the folder scripts.
PLATFORM_PREREQS  = platform/openbsd.prereqs

# The options of every link that name folders of libraries.
PLATFORM_LDFLAGS  = -L/usr/local/lib -L/usr/X11R6/lib

# Where the headers of X11 and Xft are, and those of FreeType.
X_INCLUDE         = /usr/X11R6/include
FREETYPE_CFLAGS   = -isystem /usr/X11R6/include/freetype2

# The packages and sets that hold the headers, for the messages.
PKG_X11_DEV       = xbase
PKG_XFT_DEV       = xbase
PKG_FONTCONFIG_DEV = xbase
PKG_FREETYPE_DEV  = xbase
PKG_PNG_DEV       = png
