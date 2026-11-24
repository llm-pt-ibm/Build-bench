#!/bin/bash
# Build recipe for uftrace, as it builds on x86_64 (its configure and make).
# It runs from the case directory in the environment envs/c-power9, with
# $BENCH_CACHE_DIR (this run's build state), $BENCH_SHARED_CACHE_DIR (caches
# kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd uftrace
# without libpython and libncursesw: the link flags of the environment's Python
# and ncurses (conda's own build flags) carry --gc-sections, which drops the
# section uftrace keeps its unit tests in
./configure --without-libpython --without-libncurses
make -j "$BENCH_JOBS"
