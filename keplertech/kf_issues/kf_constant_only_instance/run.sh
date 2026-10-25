#!/usr/bin/env bash
# SEC of top.vhdl against itself. q depends on a constant-only child instance, r does not.
# Env: KF (kepler-formal binary, default: kepler-formal on PATH).
set -u
KF=${KF:-kepler-formal}
HERE=$(cd "$(dirname "$0")" && pwd)
out=$HERE/work; rm -rf "$out"; mkdir -p "$out"; cd "$out"
"$KF" --version > env.txt 2>&1
"$KF" -vhdl -v sec --report-skipped-pos --vhdl_design1_top top --vhdl_design2_top top \
  --design1 "$HERE/top.vhdl" --design2 "$HERE/top.vhdl" > sec.log 2>&1
rc=$?; echo "exit=$rc" >> sec.log
grep -E "critical|checked-output coverage|SEC (partially )?proved|^\s+- q|exit=" sec.log | cut -c1-260
exit $rc
