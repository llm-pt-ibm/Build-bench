#!/bin/bash
# Build recipe for megahit (a de novo assembler of metagenomes from short
# reads), as it builds on x86_64: CMake, as upstream builds it (megahit_core
# with BMI2 and POPCNT, megahit_core_popcnt and megahit_core_no_hw_accel, which
# the megahit driver picks from at run time). It runs from the case directory
# in the environment envs/c-power9, with $BENCH_CACHE_DIR (this run's build
# state), $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd megahit
cmake -S . -B _build -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5
cmake --build _build --parallel "$BENCH_JOBS"
