#!/bin/bash
# Acceptance test of criterion: checks, without network, that what build.sh left in
# $BENCH_SRC_DIR works ($BENCH_CACHE_DIR: scratch space, $TEST_PYTHON: the test
# environment's Python). It passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/criterion
# the package's own tests
meson test -C "$src/build" --print-errorlogs --num-processes "$BENCH_JOBS"
