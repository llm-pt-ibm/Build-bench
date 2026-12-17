#!/bin/bash
# Build recipe for lite-xl-plugin-manager, as it builds on x86_64: Meson
# against the system's libraries, with lpm.lua built into the executable
# (-Dstatic=true), as distributions package it. It runs from the case directory
# in the environment envs/lpm-power9, with $BENCH_JOBS parallel jobs.
set -euo pipefail
cd lite-xl-plugin-manager
# -pthread: lpm.c calls pthread_create and pthread_join, which the glibc of the
# environment (2.28, the build container's) keeps in libpthread, not in libc
LDFLAGS="${LDFLAGS:-} -pthread" meson setup build -Dstatic=true
meson compile -C build -j "$BENCH_JOBS"
