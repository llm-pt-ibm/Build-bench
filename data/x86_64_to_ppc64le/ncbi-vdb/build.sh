#!/bin/bash
# Build recipe for ncbi-vdb (the NCBI VDB libraries that the SRA Toolkit reads
# sequence archives with), as it builds on x86_64: CMake, libraries and tests
# (LIBS_ONLY=OFF), as upstream builds it. It runs from the case directory in
# the environment envs/c-power9, with $BENCH_CACHE_DIR (this run's build
# state), $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd ncbi-vdb
cmake -S . -B _build -DCMAKE_BUILD_TYPE=Release -DLIBS_ONLY=OFF
cmake --build _build --parallel "$BENCH_JOBS"
