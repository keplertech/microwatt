#!/bin/sh
# Usage: prepare_sources.sh [rev] [name]
# Export the Microwatt sources of <rev> (default HEAD) into build/src/<name>
# (default name: the short hash). The repository checkout is never modified.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/.." && pwd)
rev=${1:-HEAD}
name=${2:-$(git -C "$repo" rev-parse --short=7 "$rev")}
dest=$here/build/src/$name
rm -rf "$dest"; mkdir -p "$dest"
git -C "$repo" archive "$rev" | tar -x -C "$dest" --exclude keplertech
echo "$(git -C "$repo" rev-parse "$rev") -> $dest"
