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

# What the Makefiles need to know of NetBSD.

# The compiler of the base system (GCC 12) lacks options of the list of
# warnings, so the compiler of the package gcc14 is used.
#
# The asan build type uses clang of the package, whose runtime library of the
# sanitizers is the package compiler-rt (the package gcc14 has none).
ifeq ($(origin CC),default)
ifeq ($(STRATA_BUILD_TYPE),asan)
CC                = /usr/pkg/bin/clang
else
CC                = /usr/pkg/gcc14/bin/gcc
endif
endif

# The feature macros of every compilation, and the folders of the headers of
# the base X Window System and of the packages.
PLATFORM_CPPFLAGS = -D_NETBSD_SOURCE -isystem /usr/X11R7/include \
                    -isystem /usr/pkg/include

# The list of what Strata can use, relative to the folder scripts.
PLATFORM_PREREQS  = platform/netbsd.prereqs

# The options of every link that name folders of libraries.  The part of the
# compiler library that is used is linked in, so that an installed program
# does not need the package of the compiler.
# Clang has no such library and rejects the option, so it is given to GCC
# only.
ifeq ($(findstring clang,$(shell $(CC) --version 2>/dev/null)),)
STATIC_LIBGCC     := -static-libgcc
else
STATIC_LIBGCC     :=
endif
PLATFORM_LDFLAGS  = $(STATIC_LIBGCC) -L/usr/X11R7/lib \
                    -Wl,-R/usr/X11R7/lib -L/usr/pkg/lib -Wl,-R/usr/pkg/lib

# The package png has the library only under its name with the version.
PNG_LIBS          = -lpng16

# Where the headers of X11 and Xft are, and those of FreeType.  The check of
# the headers of the Viewer has these options alone, so every folder is here.
X_INCLUDE         = /usr/X11R7/include
FREETYPE_CFLAGS   = -isystem /usr/X11R7/include \
                    -isystem /usr/X11R7/include/freetype2 \
                    -isystem /usr/pkg/include

# The packages that hold the headers, for the messages, each one word.
PKG_X11_DEV       = set:xcomp
PKG_XFT_DEV       = set:xcomp
PKG_FONTCONFIG_DEV = set:xcomp
PKG_FREETYPE_DEV  = set:xcomp
PKG_PNG_DEV       = png
