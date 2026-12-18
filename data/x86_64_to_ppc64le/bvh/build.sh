#!/bin/bash
# Build recipe for bvh (a header-only C++20 library of bounding volume
# hierarchies, for ray tracing), as it builds on x86_64: CMake with its tests
# and examples (simple_example, threadpool_test, serialize, benchmark), as
# upstream builds them. It runs from the case directory in the environment
# envs/c-power9, with $BENCH_CACHE_DIR (this run's build state),
# $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd bvh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build --parallel "$BENCH_JOBS"
