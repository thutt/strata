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
# What the scripts of Strata need to know of Linux: Debian and Ubuntu (apt),
# and the Red Hat family (Fedora, Rocky Linux, AlmaLinux, CentOS Stream and
# RHEL; dnf).  This file is sourced by scripts/setup, strata-build,
# check-tools, strata-doctor and strata-install; it is installed as
# share/strata/platform.sh.  The names of other systems are in the files
# next to this one.  The two families differ in their packages only: the
# programs of Strata are the same.

platform_name="linux"

# The programs that are not found by the same name everywhere.
platform_make="make"
platform_bash="/bin/bash"
platform_tar="tar"

# Where an administrator's install goes.
platform_prefix="/usr"

# The names of the system in sentences about its packages.
platform_system="Debian or Ubuntu"
platform_packages_of="Debian and Ubuntu"

# How packages are installed.  The installer "apt" has the whole support of
# strata-install; "packages" is a plain install command.
platform_installer="apt"
platform_manager="apt"
platform_install_command="sudo apt-get install --no-install-recommends"
platform_install_failed="If it fails (404, or a package not found), run \
sudo apt-get update first."

# The folders in which Strata looks for a program (src/platform_linux.c).
platform_program_dirs=(/usr/bin /bin /usr/local/bin /usr/sbin)
platform_texlive_root="/usr/local/texlive"

# The folders of the headers, and the folder of the thesaurus.
platform_include_dirs=(/usr/include /usr/include/*-linux-gnu
                       /usr/local/include)
platform_thesaurus_dir="/usr/share/mythes"

# The list of what Strata can use, relative to the folder scripts.
platform_prereqs="prereqs.list"

# Whether the tests that need bwrap can run on this system.
platform_has_bwrap="yes"

# The family of this system.  It is redhat when a word of ID or ID_LIKE in
# the file /etc/os-release (or in the file that the variable STRATA_OS_RELEASE
# names) is rhel, fedora, centos, rocky or almalinux, and debian for every
# other system.  The tests set STRATA_TEST_PLATFORM to linux or to redhat to
# stand in for a system of one family on a machine of the other.
platform_family="debian"

# Whether the system is Rocky Linux: it is yes when a word of ID or ID_LIKE in
# the same file is rocky.  Only Rocky Linux needs the repositories CRB and
# EPEL enabled by hand.
platform_rocky="no"

case "${STRATA_TEST_PLATFORM:-}" in
    linux)
        platform_family="debian"
        ;;
    redhat)
        platform_family="redhat"
        ;;
    *)
        platform_os_release="${STRATA_OS_RELEASE:-/etc/os-release}"

        if [ -r "${platform_os_release}" ]; then
            while IFS= read -r platform_line; do
                case "${platform_line}" in
                    ID=*|ID_LIKE=*)
                        platform_line="${platform_line#*=}"
                        platform_line="${platform_line//[\"\']/}"

                        for platform_word in ${platform_line}; do
                            case "${platform_word}" in
                                rocky)
                                    platform_family="redhat"
                                    platform_rocky="yes"
                                    ;;
                                rhel|fedora|centos|almalinux)
                                    platform_family="redhat"
                                    ;;
                            esac
                        done
                        ;;
                esac
            done < "${platform_os_release}"
        fi
        ;;
esac

unset platform_os_release platform_line platform_word

# The Red Hat family: the packages are RPM packages, installed with dnf by
# the installer "packages" (the list of what Strata can use is its own).
if [ "${platform_family}" = "redhat" ]; then
    platform_system="Fedora or Rocky Linux"
    platform_packages_of="Fedora and Rocky Linux"
    platform_installer="packages"
    platform_manager="dnf"
    # The option strict=0 skips the packages that the repositories of the
    # system do not have (the programs of the X11 tests on Rocky Linux), which
    # check-tools tells in a note.
    platform_install_command="sudo dnf install --setopt=install_weak_deps=False"
    platform_install_command="${platform_install_command} --setopt=strict=0"
    platform_install_failed="If a package is not found, run sudo dnf \
makecache (Rocky: CRB, EPEL)."
    platform_include_dirs=(/usr/include /usr/local/include)
    platform_prereqs="platform/redhat.prereqs"
fi


# Prints what check-tools says about an install of packages that fails.
function platform_check_failed
{
    if [ "${platform_family}" = "redhat" ]; then
        echo "${platform_install_failed}"

        return 0
    fi

    echo "If it fails with 404 Not Found, the package index is old: run" \
         "sudo apt-get update"
    echo "and repeat the command."
}


# Prints the full path of ${1}, which does not have to exist.
function platform_realpath
{
    realpath -m -- "${1}"
}


# Prints the checksum line of each file, as sha256sum does.
function platform_sha256sum
{
    sha256sum "${@}"
}


# Prints the number of processors.
function platform_jobs
{
    nproc 2>/dev/null || echo 2
}


# Succeeds when the loader knows the shared library ${1}.
function platform_have_library
{
    local libs

    libs="$(ldconfig -p 2>/dev/null || /sbin/ldconfig -p 2>/dev/null ||
            true)"

    case "${libs}" in
        *"${1}"*) return 0 ;;
    esac

    return 1
}


# Prints the package that holds the item ${1} of check-tools; ${2} is the
# name of the package of Debian and Ubuntu.  A minus sign says that the Red
# Hat family has no package for the item.
function platform_package
{
    if [ "${platform_family}" != "redhat" ]; then
        echo "${2}"

        return 0
    fi

    case "${1}" in
        "cc or gcc") echo "gcc" ;;
        make|git|python3|curl|unzip|xdotool|bubblewrap)
            echo "${1}" ;;
        X11/Xlib.h) echo "libX11-devel" ;;
        X11/Xft/Xft.h) echo "libXft-devel" ;;
        freetype2/ft2build.h) echo "freetype-devel" ;;
        fontconfig/fontconfig.h) echo "fontconfig-devel" ;;
        png.h) echo "libpng-devel" ;;
        Xvfb) echo "xorg-x11-server-Xvfb" ;;
        xwd) echo "xwd" ;;
        xwininfo) echo "xwininfo" ;;
        xprop) echo "xprop" ;;
        pdftotext|pdfinfo|pdftoppm|pdffonts) echo "poppler-utils" ;;
        lp) echo "cups-client" ;;
        gs) echo "ghostscript" ;;
        pdflatex|latex) echo "texlive-latex" ;;
        dvipdfmx) echo "texlive-dvipdfmx" ;;
        kpsewhich) echo "texlive-kpathsea" ;;
        dvipng) echo "texlive-dvipng" ;;
        adjustbox.sty) echo "texlive-adjustbox" ;;
        needspace.sty) echo "texlive-needspace" ;;
        extarticle.cls) echo "texlive-extsizes" ;;
        pmboxdraw.sty) echo "-" ;;
        geometry.sty) echo "texlive-geometry" ;;
        lineno.sty) echo "texlive-lineno" ;;
        amsmath.sty) echo "texlive-amsmath" ;;
        amssymb.sty) echo "texlive-amsfonts" ;;
        8r.enc) echo "texlive-dvips" ;;
        ecrm1095.tfm) echo "texlive-ec" ;;
        preview.sty) echo "tex-preview" ;;
        standalone.cls) echo "texlive-standalone" ;;
        tikz.sty) echo "texlive-pgf" ;;
        ulem.sty) echo "texlive-ulem" ;;
        xcolor.sty) echo "texlive-xcolor" ;;
        setspace.sty) echo "texlive-setspace" ;;
        pdflscape.sty) echo "texlive-pdflscape" ;;
        fancyhdr.sty) echo "texlive-fancyhdr" ;;
        lmodern.sty) echo "texlive-lm" ;;
        ptmr8t.tfm) echo "texlive-times" ;;
        phvb8t.tfm) echo "texlive-helvetic" ;;
        pplr8t.tfm) echo "texlive-palatino" ;;
        tgtermes.sty) echo "texlive-tex-gyre" ;;
        pcrr8t.tfm) echo "texlive-courier" ;;
        pagk8t.tfm) echo "texlive-avantgar" ;;
        pbkl8t.tfm) echo "texlive-bookman" ;;
        pncr8t.tfm) echo "texlive-ncntrsbk" ;;
        pzcmi8t.tfm) echo "texlive-zapfchan" ;;
        bchr8t.tfm) echo "texlive-charter" ;;
        putr8t.tfm) echo "texlive-utopia" ;;
        "aspell or hunspell") echo "hunspell hunspell-en-US" ;;
        "${platform_thesaurus_dir}") echo "mythes-en" ;;
        /usr/share/fonts/dejavu-sans-mono-fonts)
            echo "dejavu-sans-mono-fonts" ;;
        /usr/share/fonts/dejavu-sans-fonts) echo "dejavu-sans-fonts" ;;
        libX11.so.*) echo "libX11" ;;
        libXft.so.*) echo "libXft" ;;
        *) echo "${2}" ;;
    esac
}


# Enables the repositories CRB and EPEL on Rocky Linux, where some of the
# packages that Strata uses are found.  Rocky Linux does not enable them.  The
# package dnf-plugins-core brings the command dnf config-manager.  Nothing is
# done on the other systems of the Red Hat family.
function platform_enable_repositories
{
    if [ "${platform_rocky}" != "yes" ]; then
        return 0
    fi

    dnf install -y epel-release dnf-plugins-core || return 1
    dnf config-manager --set-enabled crb || return 1
}


# Installs the packages ${@} on the Red Hat family, without the weak
# dependencies, which would add many packages that Strata does not use.  The
# option strict=0 skips the packages that the repositories of the system do
# not have (the thesaurus mythes-en has no package on Rocky Linux 10): without
# it dnf installs nothing at all.  On Rocky Linux the repositories CRB and EPEL
# are enabled first.
function platform_install_packages
{
    platform_enable_repositories || return 1

    dnf install -y --setopt=install_weak_deps=False --setopt=strict=0 "${@}"
}


# Prints the lines that introduce the report of strata-doctor.
function platform_doctor_intro
{
    if [ "${platform_family}" = "redhat" ]; then
        echo "Optional programs, files and libraries that Strata can use" \
             "(Fedora"
        echo "and Rocky Linux package names).  What is missing is listed below"
        echo "with the package and with what is lost without it."

        return 0
    fi

    echo "Optional programs, files and libraries that Strata can use (Debian"
    echo "and Ubuntu package names; they are the same on Ubuntu 24.04 and"
    echo "26.04).  What is missing is listed below with the package and with"
    echo "what is lost without it."
}


# Checks what the asan build type needs of this system.  Prints what is
# missing and returns 1, or prints nothing and returns 0.  Nothing is
# needed beyond the compiler of the build.
function platform_asan_check
{
    return 0
}
