#!/bin/bash
# Acceptance test of giada: the built giada runs its test suite (Catch2, with
# --run-tests: actions, channels, MIDI, patches, wave reading, rendering and
# effects). It runs without network on what build.sh left in $BENCH_SRC_DIR
# ($BENCH_CACHE_DIR: scratch space) and passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/giada
giada=$(find "$src/build" -maxdepth 2 -type f -name giada -perm -u+x | head -1)
[ -n "$giada" ] || { echo "error: the build left no giada executable"; exit 1; }
export HOME=$BENCH_CACHE_DIR/giada-home; mkdir -p "$HOME"
cd "$src"   # the tests read tests/resources
"$giada" --run-tests
echo "PASS giada"
