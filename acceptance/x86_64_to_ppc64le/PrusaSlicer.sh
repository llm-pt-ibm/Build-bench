#!/bin/bash
# Acceptance test of PrusaSlicer: its unit tests pass (geometry, slicing, SLA,
# arrangement), and the command line slices the 20 mm calibration cube of its
# test data into G-code. It runs without network on what build.sh left in
# $BENCH_SRC_DIR ($BENCH_CACHE_DIR: scratch space) and passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/PrusaSlicer
cli=$(ls "$src"/build/src/prusa-slicer 2>/dev/null | head -1)
[ -n "$cli" ] && [ -x "$cli" ] || { echo "error: the build left no build/src/prusa-slicer"; exit 1; }
work=$BENCH_CACHE_DIR/prusaslicer-acceptance
rm -rf "$work"; mkdir -p "$work"
export HOME=$work
"$cli" --help > /dev/null
"$cli" --export-gcode --load "$src/tests/data/default_fff.ini" --output "$work/cube.gcode" "$src/tests/data/20mm_cube.obj"
layers=$(grep -c "^;LAYER_CHANGE" "$work/cube.gcode" || true)
echo "cube.gcode: $layers layers"
[ "$layers" -ge 50 ] || { echo "FAIL: too few layers in the G-code"; exit 1; }
ctest --test-dir "$src/build" --output-on-failure --no-tests=error -j "$BENCH_JOBS"
echo "PASS PrusaSlicer"
