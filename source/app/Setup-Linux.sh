#!/bin/sh
set -eu
export PYTHON_JIT=1
if [ "${SUITE_JIT:-1}" = 0 ]; then export PYTHON_JIT=0; fi
exec "${SUITE_PYTHON:-python3.14}" -I -B "$(dirname "$0")/desktop_setup.py" "$@"
