#!/bin/bash
# Build recipe for vlang (the V compiler), as it builds on x86_64: the
# bootstrap compiler from the C that V was transpiled to (vc/v.c, the snapshot
# the distribution pins for 0.5.3), then V built by itself from cmd/v, with gcc
# and V's bundled garbage collector, as the distribution builds it. It runs
# from the case directory in the environment envs/tools-power9, with
# $BENCH_CACHE_DIR (this run's build state), $BENCH_SHARED_CACHE_DIR (caches
# kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd v
export VCACHE=$BENCH_CACHE_DIR/vcache VMODULES=$BENCH_CACHE_DIR/vmodules VTEST_SANDBOXED_PACKAGING=yes
gcc -O2 -std=gnu11 -pthread -w -o v-stage0 ../vc/v.c -lm -lpthread
./v-stage0 -cc gcc -no-parallel -o v cmd/v
./v version
