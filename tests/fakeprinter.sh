#!/bin/bash
# Copyright (c) 2026 Logic Magicians Software
#
# A stand-in for the Printer (strprint), for tests/pvcache.py.  It records
# each run in the file named by PVLOG ("run" and the SHA-256 of the part
# document it was given), writes a DVI file of PVDVI_BYTES bytes (default
# 200) to the file after -o, and writes an error file that says no errors,
# with the status PVPR_STATUS (default 0), which is also its exit status.
#
set -o pipefail;
set -o nounset;

doc="${1}"
out=""
errs=""

while [ "${#}" -gt 0 ]; do
    case "${1}" in
        -o)
            out="${2}"
            shift
            ;;
        --errors)
            errs="${2}"
            shift
            ;;
    esac

    shift
done

sum="$(sha256sum "${doc}" | cut -d' ' -f1)"
echo "run ${sum}" >> "${PVLOG}"
printf '\367\002' > "${out}"
head -c "${PVDVI_BYTES:-200}" /dev/zero >> "${out}"
status="${PVPR_STATUS:-0}"

if [ -n "${errs}" ]; then
    {
        echo "STRATA-ERRORS 1"
        echo "end errors=0 warnings=0 dropped=0 status=${status}"
    } > "${errs}"
fi

exit "${status}"
