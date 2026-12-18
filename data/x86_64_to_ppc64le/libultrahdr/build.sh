#!/bin/bash
# Build recipe for libultrahdr, as it builds on x86_64: CMake with the system's
# libjpeg, without libheif, with the example application (ultrahdr_app), as
# upstream builds it by default. It runs from the case directory in the
# environment envs/gui-power9, with $BENCH_CACHE_DIR (this run's build state),
# $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd libultrahdr
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DUHDR_ENABLE_HEIF=OFF
cmake --build build --parallel "$BENCH_JOBS"
