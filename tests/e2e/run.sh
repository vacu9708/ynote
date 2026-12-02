#!/usr/bin/env bash
# Run the end-to-end tests: build the package, install it in a clean Ubuntu
# with a virtual desktop, and drive the installed Ynote there.
#
#     tests/e2e/run.sh                                  # Ubuntu 26.04
#     tests/e2e/run.sh 22.04                            # another release
#     tests/e2e/run.sh all                              # every Ubuntu release
#     tests/e2e/run.sh debian-12                        # Debian 12, not in all
#     tests/e2e/run.sh 26.04 tests/e2e/test_tables.py -k L21
#     PACKAGE=snap tests/e2e/run.sh all                 # the snap, not the .deb
#     E2E_WM=openbox tests/e2e/run.sh                   # on openbox, not GNOME's
#
# The tests chosen, all of them or those that test files and pytest arguments
# name, are shared evenly among containers that run at once: as many as keep
# PER_SHARD tests (default 6) in each, up to JOBS (by default one per
# processor) in all, among the releases. A few tests run in one container, as
# starting one takes longer than they do. The images come from
# tests/e2e/Dockerfile (see its header). The output of each run, and
# screenshots and app logs of failed tests, are left in tests/e2e/out/.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
RELEASE="${1:-26.04}"
if [ $# -gt 0 ]; then shift; fi
case "$RELEASE" in
    all) RELEASES=(26.04 22.04) ;;
    *) RELEASES=("$RELEASE") ;;
esac
JOBS="${JOBS:-$(nproc)}"
label() {  # release
    case "$1" in
        debian-*) echo "Debian ${1#debian-}" ;;
        *) echo "Ubuntu $1" ;;
    esac
}

OUT="$ROOT/tests/e2e/out"
# A run that failed keeps its output in out.failed/, so a rerun that passes
# does not take away the screenshots and logs of what failed.
if grep -qlE '^(FAILED|ERROR)' "$OUT"/*.txt 2>/dev/null; then
    rm -rf "$OUT.failed" && mv "$OUT" "$OUT.failed"
fi
rm -rf "$OUT" && mkdir -p "$OUT"
# The snap is unpacked where snapd mounts it, beside its base, which the
# host's snap of it stands for (in_container.sh).
MOUNTS=()
if [ "${PACKAGE:-deb}" = snap ]; then
    snap_file="$("$ROOT/build-snap.sh" | tail -1)"
    # Off the checkout, which may be on a file system without symbolic links.
    unpacked="${XDG_CACHE_HOME:-$HOME/.cache}/ynote/snap-e2e"
    rm -rf "$unpacked"
    unsquashfs -q -d "$unpacked" "$snap_file" >/dev/null
    MOUNTS=(-v "$unpacked:/snap/ynote/x1:ro" -v /snap/core24/current:/snap/core24/current:ro)
else
    "$ROOT/build-deb.sh" >/dev/null
fi

run() {  # release, log name, shard, pytest arguments...
    local release="$1" log="$2" shard="$3"
    shift 3
    docker run --rm --init -v "$ROOT":/src:ro -v "$OUT":/out "${MOUNTS[@]}" \
        -e YNOTE_E2E=1 -e E2E_WM="${E2E_WM:-mutter}" -e SHARD="$shard" "ynote-e2e:$release" \
        /src/tests/e2e/in_container.sh -W ignore::DeprecationWarning "$@" \
        > "$OUT/$log.txt" 2>&1
}

# How many tests are chosen: a collection, in the image without its desktop,
# takes under a second.
count() {  # release, pytest arguments...
    local release="$1"
    shift
    docker run --rm -v "$ROOT":/src:ro -w /src -e YNOTE_E2E=1 "ynote-e2e:$release" bash -c '
        paths=(tests/e2e)
        for arg in "$@"; do
            case "$arg" in tests/*) paths=() ;; esac
        done
        python3 -m pytest -p no:cacheprovider -q --collect-only "${paths[@]}" "$@" 2>/dev/null | grep -c "::" || true
    ' bash "$@"
}

PER_SHARD="${PER_SHARD:-6}"
pids=()
for release in "${RELEASES[@]}"; do
    tests="$(count "$release" "$@")"
    shards=$(( (tests + PER_SHARD - 1) / PER_SHARD ))
    cap=$(( JOBS / ${#RELEASES[@]} ))
    [ "$shards" -gt "$cap" ] && shards=$cap
    [ "$shards" -lt 1 ] && shards=1
    echo "==> $(label "$release"): $tests tests in $shards container(s)"
    if [ "$shards" -eq 1 ]; then
        run "$release" "$release-1of1" "" "$@" &
        pids+=($!)
    else
        for shard in $(seq 0 $((shards - 1))); do
            run "$release" "$release-$((shard + 1))of$shards" "$shard/$shards" "$@" &
            pids+=($!)
        done
    fi
done
status=0
for pid in "${pids[@]}"; do
    if ! wait "$pid"; then status=1; fi
done
total() {  # the last summary line of a log, the words that name the counts
    { echo "$1" | grep -oE "[0-9]+ ($2)" | grep -oE '[0-9]+' || true; } | awk '{s += $1} END {print s + 0}'
}
for release in "${RELEASES[@]}"; do
    passed=0; failed=0
    for log in "$OUT/$release-"*of*.txt; do
        line="$(grep -E '[0-9]+ (passed|failed|errors?)' "$log" | tail -1 || true)"
        if [ -z "$line" ]; then
            echo "no result in $log"
            failed=$((failed + 1))
        fi
        passed=$((passed + $(total "$line" passed)))
        failed=$((failed + $(total "$line" 'failed|errors?')))
        grep -E '^(FAILED|ERROR)' "$log" || true
    done
    echo "$(label "$release"): $passed passed, $failed failed"
    [ "$failed" -eq 0 ] || status=1
done
exit $status
