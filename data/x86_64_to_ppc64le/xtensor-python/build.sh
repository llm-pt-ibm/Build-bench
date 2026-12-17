#!/bin/bash
# Build recipe for xtensor-python, as it builds on x86_64: CMake with the unit
# tests, as the distribution builds them. It runs from the case directory in
# the environment envs/py-power9, with $BENCH_CACHE_DIR (this run's build
# state), $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd xtensor-python
# C++20, which the xtensor of the environment (0.27) requires, in the Release
# flags: they come after the -std that test/ and benchmark/ add to
# CMAKE_CXX_FLAGS (c++17, c++14), and both build as Release
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTS=ON -DPYTHON_EXECUTABLE="$(command -v "${PYTHON:-python3}")" \
  -DCMAKE_CXX_FLAGS_RELEASE="-O3 -DNDEBUG -std=c++20"
cmake --build build --parallel "$BENCH_JOBS"
