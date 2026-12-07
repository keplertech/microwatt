#!/usr/bin/env bash
# Env: PY = a python with naja-scope >= 0.3.1 and naja-schematic >= 0.5.0
#      (pip install "naja-scope[schematic]==0.3.1" "naja-schematic==0.5.0").
# Exit status: 0 when every check passes.
set -u -o pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
"${PY:-python3}" -B "$HERE/check.py" 2>&1 | grep -E '^(versions|systemverilog|vhdl|summary) '
