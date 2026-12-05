#!/usr/bin/env bash
# kepler-formal SEC runs on e900a4f, the newest commit najaeda 0.7.33 (kepler-formal 1.0.0's
# pinned version) can load. One at a time:
#   self:      e900a4f against itself (must prove)
#   injected:  e900a4f against a copy edited by najaeda with inject_bug.py (must NOT prove)
# Each run is capped at ${KF_TIMEOUT:-1800} s. Results in results/kf/e900a4f_<run>/.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
PY=${PY_KF:-$HERE/build/venv-kf/bin/python}
"$HERE/prepare_sources.sh" e900a4f > /dev/null
src=$HERE/build/src/e900a4f
run() { name=$1; shift; mkdir -p "$HERE/results/kf/$name"
    echo "-- $name"
    perl -e 'alarm shift; exec @ARGV' "${KF_TIMEOUT:-1800}" /usr/bin/time -l "$PY" "$HERE/run_sec.py" "$name" "$@" \
        > "$HERE/results/kf/$name/run.log" 2>&1
    rc=$?; echo "exit=$rc" >> "$HERE/results/kf/$name/run.log"
    # stopped by the time limit: record it (written by this script, not by kepler-formal)
    if [ $rc = 142 ] && [ ! -f "$HERE/results/kf/$name/result.json" ]; then
        edit=$(sed -n 's/^edit: //p' "$HERE/results/kf/$name/run.log"); edit=${edit:-null}
        printf '{"status": "timeout", "note": "no verdict within %s s; written by sec_e900a4f.sh, not by kepler-formal", "edit": %s, "unproven_outputs": [], "skipped_observed_outputs": []}\n' \
            "${KF_TIMEOUT:-1800}" "$edit" > "$HERE/results/kf/$name/result.json"
    fi
    grep -E '"status"|"proven"|"total"|sec_seconds|max_rss|^exit=|Error' "$HERE/results/kf/$name/result.json" "$HERE/results/kf/$name/run.log" 2>/dev/null | sed 's/^/   /'
}
for r in ${RUNS:-self injected}; do case $r in
    self)     run e900a4f_self "$src" "$src" ;;
    injected) run e900a4f_injected "$src" --candidate "$HERE/inject_bug.py" ;;
esac; done
