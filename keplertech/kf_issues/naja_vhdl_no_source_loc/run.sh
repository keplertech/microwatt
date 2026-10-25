#!/usr/bin/env bash
# Ask naja-scope for the source line of each cell of the same register in SV and VHDL.
# Env: NAJA_SCOPE (naja-scope checkout), PY (python matching the najaeda build);
#      najaeda must be importable (PYTHONPATH).
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
cd "${NAJA_SCOPE:?set NAJA_SCOPE to the naja-scope checkout}/src"
PYTHONPATH=.:${PYTHONPATH:-} "${PY:-python3}" -B "$HERE/check.py" 2>&1 | grep -E '^(systemverilog|vhdl) '
