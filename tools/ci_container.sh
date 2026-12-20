#!/bin/sh
# The checks job's entry, and the same run on a developer's machine: the build image's `ci` stage is built from the
# checked tree's own packaging/Containerfile (podman reuses its cached layers), then tools/ci_checks.sh runs in a
# throwaway container over a read-only mount of that tree.
#
#     tools/ci_container.sh [TREE]     # TREE: an exported folder, a checkout; by default the tree this script is in
#
# The container takes the options of packaging/build.py's podman_run: no relabel of the tree (label=disable), no
# proxy variable passed, every value given here by -e. It runs as the image's `builder` (uid 1000) with the caller's
# own account mapped to it, so that the tree is readable whatever its mode, and a check that relies on a refused
# permission never runs as root. The network stays on: pip and npm fetch the pinned versions inside the container.
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)         # the tree this script is in
tree=$(CDPATH= cd -- "${1:-$here}" && pwd)                   # the tree to check, absolute
image=localhost/ade-ci:jammy                                 # the `ci` stage, under a local name of its own
# The `ci` stage alone; the pinned base pulled only when missing; no proxy variable passed
podman build --http-proxy=false --pull=missing --target ci -f "$tree/packaging/Containerfile" -t "$image" \
    "$tree/packaging"
# The checks, as builder (the caller mapped to uid 1000), the tree read-only at /src, nothing relabelled
exec podman run --rm --http-proxy=false --security-opt label=disable \
    --userns=keep-id:uid=1000,gid=1000 --user 1000:1000 \
    -v "$tree:/src:ro" -e HOME=/home/builder -e LANG=C.UTF-8 \
    "$image" sh /src/tools/ci_checks.sh /src
