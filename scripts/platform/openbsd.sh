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
#
# What the scripts of Strata need to know of OpenBSD (linux.sh says what
# each name is).  This file is installed as share/strata/platform.sh.

platform_name="openbsd"

# The family of the packages: there is only the one of the BSD systems.
platform_family="bsd"

# The programs that are not found by the same name everywhere: make is GNU
# make, and bash and GNU tar come from packages.
platform_make="gmake"
platform_bash="/usr/local/bin/bash"
platform_tar="gtar"

# Where an administrator's install goes.
platform_prefix="/usr/local"

platform_system="OpenBSD"
platform_packages_of="OpenBSD"

platform_installer="packages"
platform_manager="pkg_add"
platform_install_command="doas pkg_add"
platform_install_failed="If a package is not found, check the address in \
/etc/installurl."

platform_program_dirs=(/usr/local/bin /usr/bin /bin /usr/local/sbin
                       /usr/sbin)
platform_texlive_root="/usr/local/texlive"

# The folder of X11 is the last one: the tests take their options from it.
platform_include_dirs=(/usr/include /usr/local/include
                       /usr/X11R6/include/freetype2 /usr/X11R6/include)
platform_thesaurus_dir="/usr/local/lib/libreoffice/share/extensions/dict-en"

platform_prereqs="platform/openbsd.prereqs"

# bwrap is a program of Linux only.
platform_has_bwrap="no"


# Prints what check-tools says about an install of packages that fails.
function platform_check_failed
{
    echo "${platform_install_failed}"
}


# Prints the full path of ${1}, which does not have to exist.  The program
# realpath of the system needs a path that exists, so the path is resolved
# here, one name at a time, by the shell alone.
function platform_realpath
{
    local path="${1}"
    local done=""
    local part
    local parts

    case "${path}" in
        /*) ;;
        *) path="${PWD}/${path}" ;;
    esac

    IFS='/' read -r -a parts <<<"${path}"

    for part in "${parts[@]}"; do
        case "${part}" in
            ''|.) continue ;;
            ..) done="${done%/*}" ;;
            *) done="${done}/${part}" ;;
        esac

        if [ -d "${done:-/}" ]; then
            done="$(cd -P -- "${done:-/}" && pwd -P)"
            done="${done%/}"
        fi
    done

    echo "${done:-/}"
}


# Prints the checksum line of each file, as sha256sum does.
function platform_sha256sum
{
    local file
    local sum

    for file in "${@}"; do
        sum="$(sha256 -q "${file}")" || return 1
        printf '%s  %s\n' "${sum}" "${file}"
    done
}


# Prints the number of processors.
function platform_jobs
{
    sysctl -n hw.ncpuonline 2>/dev/null || echo 2
}


# Installs the packages that are named.
function platform_install_packages
{
    pkg_add -I "${@}"
}


# Succeeds when the shared library ${1} is installed.  The number of a
# version of OpenBSD is not that of Linux, so any version counts.
function platform_have_library
{
    local name="${1%.so*}.so"
    local dir

    for dir in /usr/local/lib /usr/X11R6/lib /usr/lib; do
        if compgen -G "${dir}/${name}.*" >/dev/null; then
            return 0
        fi
    done

    return 1
}


# Prints the name of each shared library that the program ${1} asks for and
# that the loader cannot find.  The loader of OpenBSD stops at the first.
function platform_missing_libraries
{
    ldd "${1}" 2>&1 |
        sed -n "s/.*can't load library '\([^']*\)'.*/\1/p" || true
}


# Prints the package that holds the item ${1} of check-tools; ${2} is the
# name of the package of Debian and Ubuntu.
function platform_package
{
    case "${1}" in
        "cc or gcc") echo "(part of the base system)" ;;
        gmake) echo "gmake" ;;
        python3) echo "python%3" ;;
        X11/*|freetype2/*|fontconfig/*) echo "(the xbase set)" ;;
        libX11.so.*|libXft.so.*) echo "(the xbase set)" ;;
        libfreetype.so.*|libfontconfig.so.*) echo "(the xbase set)" ;;
        Xvfb|xwd|xwininfo) echo "(the xserv and xbase sets)" ;;
        png.h|libpng*) echo "png" ;;
        xdotool|curl) echo "${1}" ;;
        unzip) echo "unzip--" ;;
        pdftotext|pdfinfo|pdftoppm|pdffonts) echo "poppler-utils" ;;
        lp) echo "cups" ;;
        pdflatex|latex|dvipdfmx|kpsewhich|dvipng) echo "texlive_base" ;;
        gs) echo "ghostscript--" ;;
        *.sty|*.cls|*.tfm) echo "texlive_texmf-full" ;;
        "aspell or hunspell") echo "hunspell" ;;
        "${platform_thesaurus_dir}") echo "libreoffice" ;;
        *) echo "${2}" ;;
    esac
}


# Prints the lines that introduce the report of strata-doctor.
function platform_doctor_intro
{
    echo "Optional programs, files and libraries that Strata can use (OpenBSD"
    echo "package names).  What is missing is listed below with the package and"
    echo "with what is lost without it."
}


# Checks what the asan build type needs of this system.  OpenBSD cannot make
# it: the compiler of the base system rejects -fsanitize=address, the base
# system has only the profile and ubsan_minimal runtimes of clang, and the
# package of GCC holds no library of the sanitizers (libasan, libubsan).
function platform_asan_check
{
    echo "The asan build type is not possible on OpenBSD: the compiler"
    echo "rejects -fsanitize=address ('unsupported option for target"
    echo "amd64-unknown-openbsd'), the base system has no runtime library"
    echo "of the sanitizers and the package gcc has none either.  Use the"
    echo "debug build type, or run the asan build on Linux, FreeBSD or"
    echo "NetBSD."

    return 1
}
