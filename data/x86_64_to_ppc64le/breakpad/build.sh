#!/bin/bash
# Build recipe for breakpad, as it builds on x86_64 (autotools): the client
# library, the processor (minidump_stackwalk) and the tools (dump_syms).
# linux-syscall-support (LSS), which DEPS puts in src/third_party/lss, comes as
# a second source. It runs from the case directory in the environment
# envs/c-power9, with $BENCH_CACHE_DIR (this run's build state),
# $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
[ -f breakpad/src/third_party/lss/linux_syscall_support.h ] || cp -a lss breakpad/src/third_party/lss
cd breakpad
[ -f Makefile ] || ./configure
make -j "$BENCH_JOBS"
