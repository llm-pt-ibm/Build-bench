#!/bin/bash
# Build recipe for brpc, as it builds on x86_64 (CMake): libbrpc and its tools.
# gflags and leveldb, which an x86_64 host takes from its distribution, are
# built first from their sources into deps/. It runs from the case directory in
# the environment envs/c-power9, with $BENCH_CACHE_DIR (this run's build
# state), $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
deps=$PWD/deps
if [ ! -f "$deps/lib/libleveldb.a" ] || [ ! -f "$deps/lib/libgflags.so" ]; then
  cmake -S gflags -B "$BENCH_CACHE_DIR/gflags-build" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="$deps" -DBUILD_SHARED_LIBS=ON -DBUILD_STATIC_LIBS=ON \
    -DCMAKE_POLICY_VERSION_MINIMUM=3.5
  cmake --build "$BENCH_CACHE_DIR/gflags-build" --parallel "$BENCH_JOBS" --target install
  cmake -S leveldb -B "$BENCH_CACHE_DIR/leveldb-build" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="$deps" -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
    -DLEVELDB_BUILD_TESTS=OFF -DLEVELDB_BUILD_BENCHMARKS=OFF
  cmake --build "$BENCH_CACHE_DIR/leveldb-build" --parallel "$BENCH_JOBS" --target install
fi
cd brpc
# brpc defines __STRICT_ANSI__ itself; with CMake's default -std=gnu++17 the
# libstdc++ of GCC 16 then defines its __int128 traits twice (on any
# architecture), so the standard mode is strict too
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DWITH_DEBUG_SYMBOLS=OFF \
  -DCMAKE_CXX_EXTENSIONS=OFF \
  -DCMAKE_PREFIX_PATH="$deps${CMAKE_PREFIX_PATH:+;$CMAKE_PREFIX_PATH}"
cmake --build build --parallel "$BENCH_JOBS"
