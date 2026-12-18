#!/bin/bash
# Build recipe for drawterm (the terminal that connects to a Plan 9 CPU server
# from Unix), as it builds on x86_64: its makefiles with the Unix
# configuration (Make.unix: X11 and OSS audio), as upstream builds it. It runs
# from the case directory in the environment envs/gui-power9, with
# $BENCH_CACHE_DIR (this run's build state), $BENCH_SHARED_CACHE_DIR (caches
# kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd drawterm
make CONF=unix
