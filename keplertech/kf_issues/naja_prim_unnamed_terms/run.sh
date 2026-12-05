#!/usr/bin/env bash
# Env: PY = a python with naja-scope >= 0.3 and najaeda installed (pip install naja-scope).
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
"${PY:-python3}" -B "$HERE/check.py" 2>&1 | grep -E '^(systemverilog|vhdl) '
