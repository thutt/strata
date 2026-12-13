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

# What the Makefiles need to know of Linux (Debian and Ubuntu).

# The feature macros of every compilation.
PLATFORM_CPPFLAGS = -D_DEFAULT_SOURCE -D_XOPEN_SOURCE=700

# The terminal frontend uses ppoll, which is declared with this macro.
%/term.o: PLATFORM_CPPFLAGS += -D_GNU_SOURCE

# The list of what Strata can use, relative to the folder scripts.  It is the
# one that scripts/platform/linux.sh names for the family of the system: the
# list of the Red Hat family names the packages of that family, and a build
# in place on it must not ask for what only the Debian packages have.
PLATFORM_PREREQS := $(shell bash -c '. $(SRCROOT)/scripts/platform/linux.sh; \
    echo "$${platform_prereqs}"')

# The options of every link that name folders of libraries.
PLATFORM_LDFLAGS  =

# Where the headers of X11 and Xft are, and those of FreeType.
X_INCLUDE         = /usr/include
FREETYPE_CFLAGS   = -I/usr/include/freetype2

# The packages that hold the headers, for the messages.
PKG_X11_DEV       = libx11-dev
PKG_XFT_DEV       = libxft-dev
PKG_FONTCONFIG_DEV = libfontconfig-dev
PKG_FREETYPE_DEV  = libfreetype-dev
PKG_PNG_DEV       = libpng-dev

# The Red Hat family (Fedora, Rocky Linux, AlmaLinux, CentOS Stream, RHEL;
# the words of ID and ID_LIKE in /etc/os-release) names the same packages
# differently.
PLATFORM_OS_WORDS := $(shell sed -n 's/^ID\(_LIKE\)\{0,1\}=//p' \
                       /etc/os-release 2> /dev/null | tr -d '"')

ifneq ($(filter rhel fedora centos rocky almalinux,$(PLATFORM_OS_WORDS)),)
PKG_X11_DEV       = libX11-devel
PKG_XFT_DEV       = libXft-devel
PKG_FONTCONFIG_DEV = fontconfig-devel
PKG_FREETYPE_DEV  = freetype-devel
PKG_PNG_DEV       = libpng-devel
endif
