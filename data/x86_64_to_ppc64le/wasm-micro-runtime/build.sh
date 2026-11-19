#!/bin/bash
# Build recipe for wasm-micro-runtime (WAMR), as it builds on x86_64: iwasm, the
# runtime of product-mini/platforms/linux, with its default options (CMake).
# SIMDe v0.8.2, which its CMake fetches with git (core/iwasm/libraries/simde),
# comes as a second source. It runs from the case directory in the environment
# envs/c-power9, with $BENCH_CACHE_DIR (this run's build state),
# $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
simde=$PWD/simde
cd wasm-micro-runtime/product-mini/platforms/linux
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DFETCHCONTENT_SOURCE_DIR_SIMDE="$simde"
cmake --build build --parallel "$BENCH_JOBS"
