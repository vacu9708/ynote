#!/usr/bin/env bash
# Build the snap into dist/, from snap/snapcraft.yaml.
#
# snapcraft builds in Ubuntu 24.04, the snap's base (core24), here in a
# Docker container rather than its own LXD one, whose network Docker's
# firewall rules can cut off. snapcraft and core24 come from the host's
# snaps. The parts it builds are kept in ~/.cache/ynote/snap-build/, on a
# file system with owners and symbolic links, so a build after a change
# redoes only what changed.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DIST_DIR="$ROOT_DIR/dist"
WORK="${XDG_CACHE_HOME:-$HOME/.cache}/ynote/snap-build"
SNAPCRAFT=/snap/snapcraft/current
CORE=/snap/core24/current

for need in docker snap; do
    if ! command -v "$need" >/dev/null 2>&1; then
        echo "error: $need is required to build the snap" >&2
        exit 1
    fi
done
for dir in "$SNAPCRAFT" "$CORE"; do
    if [ ! -d "$dir" ]; then
        echo "error: $dir is missing: sudo snap install snapcraft --classic" >&2
        exit 1
    fi
done

VERSION="$(sed -n "s/^__version__ = '\(.*\)'$/\1/p" "$ROOT_DIR/ynote/__init__.py")"
SNAP_FILE="$DIST_DIR/ynote_${VERSION}_amd64.snap"

# The project as it is checked out, changes and new files too.
mkdir -p "$WORK/project"
(cd "$ROOT_DIR" && git ls-files -z --cached --others --exclude-standard) \
    | rsync -a --delete --from0 --files-from=- "$ROOT_DIR/" "$WORK/project/"

docker run --rm \
    -v "$WORK/project:/project" -v "$WORK/state:/root/.local/state" \
    -v "$SNAPCRAFT:$SNAPCRAFT:ro" -v "$CORE:$CORE:ro" \
    -e SNAP="$SNAPCRAFT" -e SNAP_NAME=snapcraft -e SNAP_ARCH=amd64 \
    -e PATH="$SNAPCRAFT/libexec/snapcraft:/usr/sbin:/usr/bin:/sbin:/bin" \
    -w /project ubuntu:24.04 bash -c "
        set -e
        trap 'chown -R $(id -u):$(id -g) /project /root/.local/state' EXIT
        apt-get update -qq >/dev/null
        apt-get install -y -qq sudo >/dev/null
        $SNAPCRAFT/bin/snapcraft prime --destructive-mode" \
    > "$WORK/output.txt" 2>&1 || {
        tail -20 "$WORK/output.txt" >&2
        echo "error: snapcraft failed; its log is in $WORK/state/snapcraft/log/" >&2
        exit 1
    }

# Packed here, as the container has no snap command.
rm -f "$SNAP_FILE"
snap pack "$WORK/project/prime" "$DIST_DIR" >/dev/null
echo "$SNAP_FILE"
