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
# What the scripts of Strata need to know of NetBSD.  This file is sourced
# by scripts/setup, strata-build, check-tools, strata-doctor and
# strata-install; it is installed as share/strata/platform.sh.  A package name
# that starts with "set:" is a set of the NetBSD installation, which pkgin
# cannot install.

platform_name="netbsd"

# The family of the packages: there is only the one of the BSD systems.
platform_family="bsd"

# The programs that are not found by the same name everywhere.
platform_make="gmake"
platform_bash="/usr/pkg/bin/bash"
platform_tar="/usr/pkg/bin/gtar"
platform_cc="/usr/pkg/gcc14/bin/gcc"

# The names of the system in sentences about its packages.
platform_system="NetBSD"
platform_packages_of="NetBSD"

# How packages are installed.
platform_installer="packages"
platform_manager="pkgin"
platform_install_command="sudo pkgin install"
platform_install_failed="If a package is not found, run sudo pkgin update \
first."
platform_set_note="The names after \"set:\" are sets of the NetBSD installation,
not packages: add them with sysinst."

# The folders in which Strata looks for a program (src/platform_netbsd.c).
platform_program_dirs=(/usr/pkg/bin /usr/bin /bin /usr/pkg/sbin /usr/sbin
                       /usr/X11R7/bin /usr/local/bin)
platform_texlive_root="/usr/local/texlive"

# The folders of the headers, and the folder of the thesaurus, whose name
# holds the version of LibreOffice.
# The folder of the headers of X11 is the last one: tests/hostsys.py reads it.
platform_include_dirs=(/usr/pkg/include /usr/include /usr/local/include
                       /usr/X11R7/include)
# No program is run here: this file is read with an empty PATH too.
platform_thesaurus_dir="/usr/pkg/libreoffice"

for platform_found in \
    /usr/pkg/libreoffice*/lib/libreoffice/share/extensions/dict-en; do
    if [ -d "${platform_found}" ]; then
        platform_thesaurus_dir="${platform_found}"
    fi
done

unset platform_found

# The folder in which an administrator installs Strata.
platform_prefix="/usr/local"

# The list of what Strata can use, relative to the folder scripts.
platform_prereqs="platform/netbsd.prereqs"

# The tests that need bwrap cannot run: there is no bwrap.
platform_has_bwrap="no"


# Prints what check-tools says about an install of packages that fails.
function platform_check_failed
{
    echo "If a package is not found, run sudo pkgin update and repeat the"
    echo "command."
    echo
    echo "The package python313 makes the program python3.13 and no program"
    echo "python3.  If python3 is still missing after the install, make it:"
    echo "    sudo ln -s /usr/pkg/bin/python3.13 /usr/pkg/bin/python3"
}


# Prints the full path of ${1}, which does not have to exist.
function platform_realpath
{
    local path="${1}"
    local rest=""

    case "${path}" in
        /*) ;;
        *)  path="${PWD}/${path}" ;;
    esac

    while [ ! -e "${path}" ] && [ "${path}" != "/" ]; do
        rest="/$(basename -- "${path}")${rest}"
        path="$(dirname -- "${path}")"
    done

    path="$(/usr/bin/realpath "${path}")" || return 1

    if [ -n "${rest}" ]; then
        path="${path%/}${rest}"
    fi

    echo "${path}"
}


# Prints the checksum line of each file, as sha256sum does.
function platform_sha256sum
{
    local file
    local sum

    for file in "${@}"; do
        sum="$(/usr/bin/sha256 -n "${file}")" || return 1
        printf '%s  %s\n' "${sum%% *}" "${file}"
    done
}


# Prints the number of processors.
function platform_jobs
{
    /sbin/sysctl -n hw.ncpu 2>/dev/null || echo 2
}


# Succeeds when the shared library ${1} is there, whatever its version.
function platform_have_library
{
    local dir

    for dir in /usr/X11R7/lib /usr/pkg/lib /usr/lib; do
        if compgen -G "${dir}/${1%%.so*}.so*" >/dev/null; then
            return 0
        fi
    done

    return 1
}


# Prints the shared libraries that the program ${1} asks for and that the
# loader cannot find.  The ldd of NetBSD names a library as -lNAME.VERSION.
function platform_missing_libraries
{
    local name='\([^ ]*\)\.\([0-9][0-9]*\)'

    ldd "${1}" 2>/dev/null |
        sed -n "s/^[[:space:]]*-l${name} => not found.*/lib\1.so.\2/p"
}


# Prints the files below the folder ${1} in order, each name followed by a
# NUL byte.  The sort of NetBSD cannot read such names, so the names are sorted
# as lines: no name of a file of Strata holds a newline.
function platform_sorted_files
{
    find "${1}" -type f | LC_ALL=C sort | tr '\n' '\0'
}


# Installs the packages that are named.
function platform_install_packages
{
    pkgin -y install "${@}"
}


# Prints the package that holds the item ${1} of check-tools; ${2} is the
# name of the package of Debian and Ubuntu.
function platform_package
{
    case "${1}" in
        cc|*/gcc)             echo "gcc14" ;;
        gmake)                echo "gmake" ;;
        python3)              echo "python313" ;;
        X11/*|freetype2/*|fontconfig/*) echo "set:xcomp" ;;
        png.h)                echo "png" ;;
        libX*)                echo "set:xbase" ;;
        Xvfb)                 echo "set:xserver" ;;
        xwd|xwininfo)         echo "set:xbase" ;;
        pdflatex|latex)       echo "tex-latex-bin" ;;
        dvipdfmx)             echo "dvipdfmx" ;;
        kpsewhich)            echo "kpathsea" ;;
        gs)                   echo "ghostscript-agpl" ;;
        pdflscape.sty)        echo "tex-pdflscape" ;;
        pdf*)                 echo "poppler-utils" ;;
        lp)                   echo "cups-base" ;;
        aspell|hunspell)      echo "hunspell hunspell-en_US" ;;
        */dict-en|*/libreoffice) echo "libreoffice" ;;
        adjustbox.sty)        echo "tex-adjustbox" ;;
        needspace.sty)        echo "tex-needspace" ;;
        extarticle.cls)       echo "tex-extsizes" ;;
        pmboxdraw.sty)        echo "tex-pmboxdraw" ;;
        type1ec.sty)          echo "tex-cm-super" ;;
        tikz.sty)             echo "tex-pgf" ;;
        ulem.sty)             echo "tex-ulem" ;;
        xcolor.sty)           echo "tex-xcolor" ;;
        setspace.sty)         echo "tex-setspace" ;;
        fancyhdr.sty)         echo "tex-fancyhdr" ;;
        lmodern.sty)          echo "tex-lm" ;;
        ptmr8t.tfm)           echo "tex-times" ;;
        phvb8t.tfm)           echo "tex-helvetic" ;;
        pplr8t.tfm)           echo "tex-palatino" ;;
        tgtermes.sty)         echo "tex-tex-gyre" ;;
        *)                    echo "${2}" ;;
    esac
}


# Prints the lines that introduce the report of strata-doctor.
function platform_doctor_intro
{
    echo "Optional programs, files and libraries that Strata can use (NetBSD"
    echo "package names).  What is missing is listed below with the package and"
    echo "with what is lost without it."
}


# Checks what the asan build type needs of this system: the compiler clang
# and the runtime library of the sanitizers, both from packages, and ASLR
# switched off for the programs that are not marked for it.  The sanitizer
# places the shadow memory of the program at a fixed range of addresses, so
# a program whose mappings the kernel puts at random addresses may meet it:
# the runtime of GCC says "This sanitizer is not compatible with enabled
# ASLR", the runtime of clang ends the program with a segmentation fault.
# Prints what is missing and returns 1, or prints nothing and returns 0.
function platform_asan_check
{
    local clang="/usr/pkg/bin/clang"
    local missing=0
    local aslr

    if [ ! -x "${clang}" ] ||
       ! ls /usr/pkg/lib/clang/*/lib/netbsd/libclang_rt.asan-*.a \
            > /dev/null 2>&1; then
        echo "The asan build type needs the packages clang and compiler-rt:"
        echo "    sudo pkgin install clang compiler-rt"
        missing=1
    fi

    aslr=$(/sbin/sysctl -n security.pax.aslr.global 2> /dev/null || echo "?")

    if [ "${aslr}" != "0" ]; then
        echo "The asan build type needs ASLR switched off for the programs"
        echo "that are not marked for it (security.pax.aslr.global is"
        echo "${aslr}); the setting is for the whole system, until the next"
        echo "boot:"
        echo "    sudo sysctl -w security.pax.aslr.global=0"
        echo "Switch it on again after the run with:"
        echo "    sudo sysctl -w security.pax.aslr.global=1"
        missing=1
    fi

    return "${missing}"
}
