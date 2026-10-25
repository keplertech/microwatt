#!/usr/bin/env bash
# Usage: regress_demo.sh <commit> [extra kepler-formal args...]
# SEC of an upstream commit against its parent, with the two self-check controls,
# run one after the other: before-before, after-after, before-after.
# Both sides get patches/dcache-nc-order.patch. Results in results/kf/<commit>_<pair>/.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
c=$(git -C "$HERE" rev-parse --short=7 "$1"); shift
"$HERE/prepare_sources.sh" "$c^" "$c/before" > /dev/null
"$HERE/prepare_sources.sh" "$c" "$c/after" > /dev/null
src=$HERE/build/src/$c
echo "== $c: $(git -C "$HERE" log -1 --format=%s "$c")"
echo "   changed core files: $(diff -rq "$src/before/patched" "$src/after/patched" | awk '{print $2}' | xargs -n1 basename | tr '\n' ' ')"
for pair in before-before after-after before-after; do
    echo "-- $pair"
    "$HERE/run_sec.sh" "${c}_$pair" "$src/${pair%-*}/patched" "$src/${pair#*-}/patched" "$@" |
        sed "s/^/   /" | cut -c1-220
done
