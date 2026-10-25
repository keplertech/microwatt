#!/bin/sh
# Usage: prepare_sources.sh [rev] [name]
# Export the sources of <rev> (default HEAD) into build/src/<name>/upstream
# (default name: upstream/patched directly under build/src) and a copy with
# patches/dcache-nc-order.patch applied into .../patched.
# The repository checkout itself is never modified.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/.." && pwd)
rev=${1:-HEAD}
dest=$here/build/src${2:+/$2}
for v in upstream patched; do
    rm -rf "$dest/$v"; mkdir -p "$dest/$v"
    git -C "$repo" archive "$rev" | tar -x -C "$dest/$v" --exclude keplertech
done
(cd "$dest/patched" && patch -p1 -s --no-backup-if-mismatch < "$here/patches/dcache-nc-order.patch")
echo "$(git -C "$repo" rev-parse "$rev") -> $dest/{upstream,patched}"
echo "patched = upstream + patches/dcache-nc-order.patch"
