#!/bin/bash
# Acceptance test of Dolphin: its unit tests pass (among them the PowerPC CPU
# emulation's: the interpreter, the page table, floating point), and the NoGUI
# frontend and dolphin-tool run. It runs without network on what build.sh left
# in $BENCH_SRC_DIR ($BENCH_CACHE_DIR: scratch space) and passes with exit
# status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/dolphin
build=$src/build
[ -x "$build/Binaries/dolphin-emu-nogui" ] || { echo "error: the build left no dolphin-emu-nogui"; exit 1; }
[ -x "$build/Binaries/dolphin-tool" ] || { echo "error: the build left no dolphin-tool"; exit 1; }
[ -x "$build/Binaries/Tests/tests" ] || { echo "error: the build left no unit tests"; exit 1; }
export HOME=$BENCH_CACHE_DIR/dolphin-home; mkdir -p "$HOME"
"$build/Binaries/dolphin-emu-nogui" --version
help=$("$build/Binaries/dolphin-tool" 2>&1 || true)
grep -qi "usage" <<< "$help" || { echo "error: dolphin-tool printed no usage"; printf '%s\n' "$help" | head; exit 1; }
# Dolphin calls enable_testing() in Source/UnitTests only: its tests are there
ctest --test-dir "$build/Source/UnitTests" --output-on-failure --no-tests=error
echo "PASS dolphin"
