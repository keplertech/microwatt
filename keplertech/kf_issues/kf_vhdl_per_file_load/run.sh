#!/usr/bin/env bash
# Elaborate Microwatt's cache_ram (from git, f341bed3) instantiated with ROW_BITS=6
# by top.vhdl, and run SEC of it against itself.
# Env: KF (kepler-formal binary, default: kepler-formal on PATH).
set -u
KF=${KF:-kepler-formal}
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(git -C "$HERE" rev-parse --show-toplevel)
out=$HERE/work; rm -rf "$out"; mkdir -p "$out"; cd "$out"
git -C "$REPO" show f341bed306a9a7281bf65200df8cc1f0a002617d:cache_ram.vhdl > cache_ram.vhdl
f=(cache_ram.vhdl "$HERE/top.vhdl")
"$KF" --version > env.txt 2>&1
"$KF" -vhdl -v sec --vhdl_design1_top top --vhdl_design2_top top \
  --design1 "${f[@]}" --design2 "${f[@]}" > sec.log 2>&1
rc=$?; echo "exit=$rc" >> sec.log
grep -E "critical|checked-output coverage|SEC verification|exit=" sec.log
exit $rc
