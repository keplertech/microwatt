#!/usr/bin/env bash
# Usage: run_sec.sh <run-name> <design1-src-dir> <design2-src-dir> [extra kepler-formal args...]
# SEC of the Microwatt core (naja_configured.vhdl: SIM=false, SoC generics) in
# design1 against design2 with kepler-formal. Results in results/kf/<run-name>/.
# Run one at a time.
set -u
KF=${KF:-kepler-formal}   # path to the kepler-formal binary
HERE=$(cd "$(dirname "$0")" && pwd)
name=$1; d1=$(cd "$2" && pwd); d2=$(cd "$3" && pwd); shift 3
out=$HERE/results/kf/$name; rm -rf "$out"; mkdir -p "$out"; cd "$out"
f1=(); f2=()
while read -r f; do f1+=("$d1/$f"); f2+=("$d2/$f"); done < "$HERE/core_files.txt"
f1+=("$HERE/naja_configured.vhdl"); f2+=("$HERE/naja_configured.vhdl")
{ "$KF" --version; echo "design1: $d1"; echo "design2: $d2"; } > env.txt 2>&1
echo "$KF -vhdl --vhdl_design1_top naja_configured --vhdl_design2_top naja_configured --design1 <design1 files> --design2 <design2 files> -v sec --report-skipped-pos $*" > cmd.txt
/usr/bin/time -l "$KF" -vhdl \
  --vhdl_design1_top naja_configured --vhdl_design2_top naja_configured \
  --design1 "${f1[@]}" --design2 "${f2[@]}" \
  -v sec --report-skipped-pos "$@" > sec.log 2>&1
rc=$?; echo "exit=$rc" >> sec.log
grep -E "checked-output coverage|proved|counterexample at|SEC verification|critical|exit=| real|maximum resident|peak memory" sec.log | grep -v "^\s*- "
exit $rc
