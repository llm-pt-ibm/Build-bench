#!/bin/bash
# Build recipe for cen64 (a cycle-accurate Nintendo 64 emulator), as it builds
# on x86_64: CMake with SDL2, GLEW, OpenGL and OpenAL, with its default
# architecture support (Native), as upstream builds it. It runs from the case
# directory in the environment envs/gui-power9, with $BENCH_CACHE_DIR (this
# run's build state), $BENCH_SHARED_CACHE_DIR (caches kept across runs) and
# $BENCH_JOBS.
set -euo pipefail
cd cen64
cmake -S . -B _build -DCMAKE_BUILD_TYPE=Release
cmake --build _build --parallel "$BENCH_JOBS"
