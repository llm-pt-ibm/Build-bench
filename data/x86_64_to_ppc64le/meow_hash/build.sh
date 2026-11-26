#!/bin/bash
# Build recipe for meow_hash, as it builds on x86_64: its own build.sh, which
# builds the example (build/meow_example) and the utilities (meow_test,
# meow_search, meow_bench) with -mavx -maes (meow_bench with -mavx2 -maes), with
# the environment's C++ compiler ($CXX, g++; upstream's default is clang++). It
# runs from the case directory in the environment envs/c-power9, with
# $BENCH_CACHE_DIR (this run's build state), $BENCH_SHARED_CACHE_DIR (caches
# kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd meow_hash
sh ./build.sh
