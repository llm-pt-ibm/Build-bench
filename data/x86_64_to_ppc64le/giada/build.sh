#!/bin/bash
# Build recipe for giada 1.6.0, as it builds on x86_64 (CMake), with its test
# suite (WITH_TESTS). Its git submodules of src/deps (JUCE, FLTK, RtAudio, ...)
# come as second sources (deps-*) at the commits the tag records, and are put in
# place as a recursive clone has them. It runs from the case directory in the
# environment envs/giada-power9, with $BENCH_CACHE_DIR (this run's build state),
# $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
for d in deps-*; do
  dest=giada/src/deps/${d#deps-}
  [ -n "$(ls -A "$dest" 2>/dev/null)" ] || { mkdir -p "$dest"; cp -a "$d/." "$dest/"; }
done
cd giada
# giada asks for C++23 and uses no modules; CMake 4 would still build the std
# module, which the libstdc++ of the environment's compiler lacks on ppc64le
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DWITH_TESTS=ON \
  -DCMAKE_CXX_SCAN_FOR_MODULES=OFF
cmake --build build --parallel "$BENCH_JOBS"
