#!/bin/bash
# Build recipe for libco, as it builds on x86_64 (CMake): the libcolib library
# and its examples. It runs from the case directory in the environment
# envs/c-power9, with $BENCH_CACHE_DIR (this run's build state),
# $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd libco
# CMakeLists.txt asks for CMake 2.8, below what CMake 4 accepts; C++17, as
# compilers before GCC 16 default to: libco names a function co_yield, a
# keyword of C++20
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
  -DCMAKE_CXX_STANDARD=17 -DCMAKE_CXX_EXTENSIONS=ON
cmake --build build --parallel "$BENCH_JOBS"
