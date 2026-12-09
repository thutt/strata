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

# What the Makefiles need to know of FreeBSD.  The packages are installed
# below /usr/local, which the compiler of the base system does not search.

# The feature macros of every compilation: none, so that every declaration of
# the system is visible.
PLATFORM_CPPFLAGS = -isystem /usr/local/include

# The list of what Strata can use, relative to the folder scripts.
PLATFORM_PREREQS  = platform/freebsd.prereqs

# The options of every link that name folders of libraries.
PLATFORM_LDFLAGS  = -L/usr/local/lib

# Where the headers of X11 and Xft are, and those of FreeType.
X_INCLUDE         = /usr/local/include
FREETYPE_CFLAGS   = -isystem /usr/local/include/freetype2

# The packages that hold the headers, for the messages.
PKG_X11_DEV       = libX11
PKG_XFT_DEV       = libXft
PKG_FONTCONFIG_DEV = fontconfig
PKG_FREETYPE_DEV  = freetype2
PKG_PNG_DEV       = png
