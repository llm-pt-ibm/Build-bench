#!/bin/bash
# Build recipe for bwa-mem2, as it builds on x86_64 (its Makefile, whose default
# target builds a binary per x86 SIMD level and the bwa-mem2 that chooses among
# them). safestringlib, a git submodule (ext/safestringlib), comes as a second
# source. It runs from the case directory in the environment envs/tools-power9,
# with $BENCH_CACHE_DIR (this run's build state), $BENCH_SHARED_CACHE_DIR
# (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
[ -f bwa-mem2/ext/safestringlib/makefile ] || cp -a safestringlib/. bwa-mem2/ext/safestringlib/
cd bwa-mem2
make -j "$BENCH_JOBS" CXX=g++
