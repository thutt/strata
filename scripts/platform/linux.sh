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
# What the scripts of Strata need to know of Linux (Debian and Ubuntu).  This
# file is sourced by scripts/setup, strata-build, check-tools, strata-doctor
# and strata-install; it is installed as share/strata/platform.sh.  The
# names of other systems are in the files next to this one.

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


# Prints what check-tools says about an install of packages that fails.
function platform_check_failed
{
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
# name of the package of Debian and Ubuntu.
function platform_package
{
    echo "${2}"
}


# Prints the lines that introduce the report of strata-doctor.
function platform_doctor_intro
{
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
