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
# Copyright (c) 2026 Logic Magicians Software

# Makefile for dviview, a DVI file viewer for X11.
#
# The targets are all, test, clean and help.
# Nothing is ever written into the source tree: the objects, the program and
# the results of the tests go into the build directory that scripts/setup
# exports (STRATA_BUILD_DIR).  The Makefile of the project passes BUILD and
# PROG itself.

CC      ?= cc
SRCDIR  := src

OUT     := $(STRATA_BUILD_DIR)
ifeq ($(OUT),)
ifneq ($(MAKECMDGOALS),help)
ifneq ($(origin BUILD)$(origin PROG),command linecommand line)
$(error STRATA_BUILD_DIR is not set: source scripts/setup first)
endif
endif
OUT     := /nonexistent
endif

BUILD   ?= $(OUT)/dviview-obj
PROG    ?= $(OUT)/term/dviview
RESULTS ?= $(OUT)/dviview-results

# The platform of this machine and the compiler options (scripts/platform).
PLATFORMDIR := ../../scripts/platform
PLATFORM := $(shell bash $(PLATFORMDIR)/name)
include $(PLATFORMDIR)/$(PLATFORM).mk
include $(PLATFORMDIR)/warnings.mk

# The build type is also a define that ../../src/build_type.h turns into
# constants.  A standalone build is a debug build.
STRATA_BUILD_TYPE ?= debug
ifeq ($(STRATA_BUILD_TYPE),release)
TYPEDEF = -DSTRATA_RELEASE
else ifeq ($(STRATA_BUILD_TYPE),asan)
TYPEDEF = -DSTRATA_ASAN
else ifeq ($(STRATA_BUILD_TYPE),debug)
TYPEDEF = -DSTRATA_DEBUG
else
$(error STRATA_BUILD_TYPE is $(STRATA_BUILD_TYPE): use debug, release or asan)
endif

# The version comes from the Makefile of the project; a standalone build
# does not know it.
ifneq ($(STRATA_VERSION),)
TYPEDEF += '-DSTRATA_VERSION="$(STRATA_VERSION)"'
endif

# The object that prints the version is made again only when the version
# changes: the stamp file is written only then.
ifneq ($(STRATA_VERSION),)
VERSION_STAMP := $(BUILD)/version
VERSION_MADE := $(shell mkdir -p $(BUILD); \
    if test ! -f $(VERSION_STAMP) || \
       test "$$(cat $(VERSION_STAMP))" != '$(STRATA_VERSION)'; then \
        printf '%s\n' '$(STRATA_VERSION)' > $(VERSION_STAMP); \
    fi)
$(BUILD)/main.o: $(VERSION_STAMP)
endif

CFLAGS  = -O2 $(WARN) $(TYPEDEF) $(FREETYPE_CFLAGS) -iquote ../../src
# A system whose package has the library only with its version names it.
PNG_LIBS ?= -lpng
LDLIBS  = $(PLATFORM_LDFLAGS) -lfreetype -lX11 $(PNG_LIBS) -lm
OBJS    = $(BUILD)/main.o $(BUILD)/dvi.o $(BUILD)/font.o $(BUILD)/tfm.o \
          $(BUILD)/pk.o $(BUILD)/fontmap.o $(BUILD)/util.o \
          $(BUILD)/gfx.o $(BUILD)/gstate.o $(BUILD)/psi.o \
          $(BUILD)/jpeg.o $(BUILD)/image.o $(BUILD)/special.o \
          $(BUILD)/render.o $(BUILD)/log.o $(BUILD)/control.o \
          $(BUILD)/mkfont.o $(BUILD)/sysprog.o $(BUILD)/platform.o

.PHONY: all test clean help

all: $(PROG)

help:
	@echo "Targets:"
	@echo "  all    Build the program dviview (the default)."
	@echo "  test   Run the Xvfb tests; prints one ok or FAIL line each."
	@echo "  clean  Remove the objects, the program and the results."
	@echo "  help   Show this list."

$(PROG): $(OBJS)
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -o $@ $(OBJS) $(LDLIBS)

# The compiler writes the dependencies of each object (-MMD -MP); the .d
# files that exist are read.  No list of headers is kept by hand.
DEPFLAGS = -MMD -MP

# A change of this Makefile (the flags, say) builds everything again.
$(BUILD)/%.o: $(SRCDIR)/%.c Makefile
	@mkdir -p $(BUILD)
	$(CC) $(CFLAGS) $(DEPFLAGS) -c -o $@ $<

# The logging module is shared with the other programs.
$(BUILD)/log.o: ../../src/log.c Makefile
	@mkdir -p $(BUILD)
	$(CC) $(CFLAGS) $(DEPFLAGS) -c -o $@ $<

$(BUILD)/sysprog.o: ../../src/sysprog.c Makefile
	@mkdir -p $(BUILD)
	$(CC) $(CFLAGS) $(DEPFLAGS) -c -o $@ $<

$(BUILD)/platform.o: ../../src/platform_$(PLATFORM).c Makefile
	@mkdir -p $(BUILD)
	$(CC) $(CFLAGS) $(DEPFLAGS) -c -o $@ $<

-include $(wildcard $(BUILD)/*.d)

$(BUILD)/shot: tests/shot.c
	@mkdir -p $(BUILD)
	$(CC) $(CFLAGS) $(DEPFLAGS) -MF $@.d -o $@ $< -lX11

test: all $(BUILD)/shot
	DVIEW_PROG=$(abspath $(PROG)) DVIEW_SHOT=$(abspath $(BUILD)/shot) \
	DVIEW_RESULTS=$(abspath $(RESULTS)) DVIEW_TYPE=$(STRATA_BUILD_TYPE) \
	bash tests/run_tests.sh

clean:
	rm -rf $(BUILD) $(PROG) $(RESULTS)
