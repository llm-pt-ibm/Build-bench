#!/bin/bash
# Build recipe for PrusaSlicer 2.9.6, as it builds on x86_64 by its Linux
# instructions (CMake against the dependency superbuild, here in the
# environment: $PRUSA_DEPS), without the GUI: the prusa-slicer command line and
# the unit tests. It runs from the case directory in the environment
# envs/prusaslicer-power9, with $BENCH_CACHE_DIR (this run's build state),
# $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd PrusaSlicer
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DSLIC3R_STATIC=1 -DSLIC3R_GUI=OFF \
  -DSLIC3R_PCH=OFF -DSLIC3R_BUILD_TESTS=ON -DCMAKE_PREFIX_PATH="$PRUSA_DEPS;$CMAKE_PREFIX_PATH"
cmake --build build --parallel "$BENCH_JOBS"
