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
# What the scripts of Strata need to know of FreeBSD (see linux.sh for what
# each name is).  This file is installed as share/strata/platform.sh.

platform_name="freebsd"

# The family of the packages: there is only the one of the BSD systems.
platform_family="bsd"

# The programs that are not found by the same name everywhere: make is GNU
# make, and bash and GNU tar come from packages.
platform_make="gmake"
platform_bash="/usr/local/bin/bash"
platform_tar="gtar"

# Where an administrator's install goes.
platform_prefix="/usr/local"

platform_system="FreeBSD"
platform_packages_of="FreeBSD"

platform_installer="packages"
platform_manager="pkg"
platform_install_command="sudo pkg install"
platform_install_failed="If a package is not found, run sudo pkg update \
first."

platform_program_dirs=(/usr/local/bin /usr/bin /bin /usr/local/sbin
                       /usr/sbin)
platform_texlive_root="/usr/local/texlive"

platform_include_dirs=(/usr/include /usr/local/include)
platform_thesaurus_dir="/usr/local/share/mythes"

platform_prereqs="platform/freebsd.prereqs"

# bwrap is a program of Linux only.
platform_has_bwrap="no"


# Prints what check-tools says about an install of packages that fails.
function platform_check_failed
{
    echo "${platform_install_failed}"
}


# Prints the full path of ${1}, which does not have to exist.  The program
# realpath of the base system needs a path that exists.
function platform_realpath
{
    local path="${1}";
    local out="";
    local part;
    local parts;

    case "${path}" in
        /*) ;;
        *)  path="${PWD}/${path}" ;;
    esac

    IFS=/ read -r -a parts <<< "${path}";

    for part in "${parts[@]}"; do
        case "${part}" in
            ""|.)
                ;;
            ..)
                out="${out%/*}"
                ;;
            *)
                out="${out}/${part}";

                if [ -d "${out}" ]; then
                    out="$(cd -P -- "${out}" && pwd)";
                    out="${out%/}";
                fi
                ;;
        esac
    done

    echo "${out:-/}";
}


# Prints the checksum line of each file, as sha256sum does.
function platform_sha256sum
{
    sha256sum "${@}"
}


# Prints the number of processors.
function platform_jobs
{
    sysctl -n hw.ncpu 2>/dev/null || echo 2
}


# Installs the packages that are named.
function platform_install_packages
{
    pkg install -y "${@}"
}


# Succeeds when the shared library ${1} is installed.
function platform_have_library
{
    local dir

    for dir in /usr/local/lib /lib /usr/lib; do
        if [ -e "${dir}/${1}" ]; then
            return 0
        fi
    done

    return 1
}


# Prints the package that holds the item ${1} of check-tools; ${2} is the
# name of the package of Debian and Ubuntu.
function platform_package
{
    case "${1}" in
        "cc or gcc") echo "(part of the base system)" ;;
        gmake) echo "gmake" ;;
        python3) echo "python3" ;;
        X11/Xlib.h|libX11.so.*) echo "libX11" ;;
        X11/Xft/Xft.h|libXft.so.*) echo "libXft" ;;
        freetype2/ft2build.h) echo "freetype2" ;;
        fontconfig/fontconfig.h) echo "fontconfig" ;;
        png.h) echo "png" ;;
        Xvfb) echo "xorg-vfbserver" ;;
        xdotool|xwd|xwininfo|curl|unzip) echo "${1}" ;;
        dvipng) echo "texlive-base" ;;
        pdftotext|pdfinfo|pdftoppm|pdffonts) echo "poppler-utils" ;;
        lp) echo "cups" ;;
        pdflatex|latex) echo "tex-basic-engines tex-formats" ;;
        dvipdfmx) echo "tex-dvipdfmx" ;;
        kpsewhich) echo "tex-kpathsea texlive-base" ;;
        gs) echo "ghostscript10" ;;
        *.sty|*.cls|*.tfm) echo "texlive-texmf" ;;
        "aspell or hunspell") echo "hunspell en-hunspell" ;;
        "${platform_thesaurus_dir}") echo "en-mythes" ;;
        *) echo "${2}" ;;
    esac
}


# Prints the lines that introduce the report of strata-doctor.
function platform_doctor_intro
{
    echo "Optional programs, files and libraries that Strata can use (FreeBSD"
    echo "package names).  What is missing is listed below with the package and"
    echo "with what is lost without it."
}


# Checks what the asan build type needs of this system.  Prints what is
# missing and returns 1, or prints nothing and returns 0.  Nothing is
# needed beyond the compiler of the build.
function platform_asan_check
{
    return 0
}
