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

# The compiler options of every build, for the Makefile of the project and
# the one of the Viewer: strict by default, every warning is an error.  The
# list is the one of the compiler: GCC, or clang when CC is clang.  The
# feature macros of the system are PLATFORM_CPPFLAGS (NAME.mk).

WARN_BASE = -std=c11 $(PLATFORM_CPPFLAGS) -Werror

WARN_GCC  = -Wall -Wextra -Wpedantic -Wshadow -Wconversion -Wsign-conversion \
           -Wcast-qual -Wcast-align=strict -Wpointer-arith \
           -Wstrict-prototypes -Wmissing-prototypes -Wmissing-declarations \
           -Wold-style-definition -Wredundant-decls -Wnested-externs \
           -Wformat=2 -Wformat-overflow=2 -Wformat-truncation=2 -Wundef \
           -Wwrite-strings -Wfloat-equal -Wlogical-op -Wduplicated-cond \
           -Wduplicated-branches -Wnull-dereference -Wjump-misses-init \
           -Wswitch-default -Wswitch-enum -Wunused-macros -Wdouble-promotion \
           -Walloca -Wvla -Wbad-function-cast -Wtrampolines \
           -Warith-conversion -Wimplicit-fallthrough=5 -Wstrict-aliasing=2 \
           -Wunused-const-variable=2 -Wcast-function-type \
           -Wmissing-include-dirs -Wformat-signedness -Walloc-zero \
           -Warray-bounds=2 -Wattribute-alias=2 -Wcomment -Wdate-time \
           -Wdisabled-optimization -Winit-self -Winvalid-pch \
           -Wmissing-field-initializers -Wshift-overflow=2 \
           -Wstringop-overflow=4 -Wunused-parameter -Wunused-local-typedefs \
           -Wtype-limits -Wunsafe-loop-optimizations -Wpacked \
           -Wvector-operation-performance -Wmultistatement-macros \
           -Wenum-conversion -Wsizeof-array-argument -Wstack-protector \
           -fstrict-flex-arrays=3 -Wstrict-flex-arrays \
           -Wtrivial-auto-var-init -Wfree-nonheap-object \
           -Wuse-after-free=3 -Wdangling-pointer=2 -Wanalyzer-too-complex

WARN_CLANG = -Wall -Wextra -Wpedantic -Wshadow -Wconversion \
           -Wsign-conversion -Wcast-qual -Wcast-align -Wpointer-arith \
           -Wstrict-prototypes -Wmissing-prototypes -Wmissing-declarations \
           -Wold-style-definition -Wredundant-decls -Wnested-externs \
           -Wformat=2 -Wformat-overflow -Wformat-truncation -Wundef \
           -Wwrite-strings -Wfloat-equal -Wnull-dereference \
           -Wswitch-default -Wswitch-enum -Wunused-macros \
           -Wdouble-promotion -Walloca -Wvla -Wbad-function-cast \
           -Wimplicit-fallthrough -Wstrict-aliasing=2 \
           -Wunused-const-variable -Wcast-function-type \
           -Wmissing-include-dirs -Wformat-signedness -Warray-bounds \
           -Wcomment -Wdate-time -Wdisabled-optimization -Winit-self \
           -Winvalid-pch -Wmissing-field-initializers -Wshift-overflow \
           -Wunused-parameter -Wunused-local-typedefs -Wtype-limits \
           -Wpacked -Wenum-conversion -Wsizeof-array-argument \
           -Wstack-protector -fstrict-flex-arrays=3

# The warnings that the asan build type turns off, of the compiler.  GCC 15
# says "argument 1 value is zero" of an allocation whose size is usz(n) after
# n was tested to be more than zero, because the range that it follows through
# the instrumented code is wrong.  Clang has no such warning and rejects the
# option as unknown, so for clang the list is empty.
ifneq ($(findstring clang,$(shell $(CC) --version 2>/dev/null)),)
WARN      = $(WARN_BASE) $(WARN_CLANG)
WARN_ASAN_OFF =
else
WARN      = $(WARN_BASE) $(WARN_GCC)
WARN_ASAN_OFF = -Wno-alloc-zero
endif
