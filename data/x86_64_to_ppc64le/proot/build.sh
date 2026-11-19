#!/bin/bash
# Build recipe for proot, as it builds on x86_64 (its GNUmakefile in src/: the
# loader, then proot). talloc, which an x86_64 host takes from its distribution
# (libtalloc-dev) and conda-forge lacks for ppc64le, is built first from its
# sources into deps/. It runs from the case directory in the environment
# envs/c-power9, with $BENCH_CACHE_DIR (this run's build state),
# $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
deps=$PWD/deps
if [ ! -f "$deps/lib/pkgconfig/talloc.pc" ]; then
  (cd talloc && ./configure --prefix="$deps" --disable-python && make -j "$BENCH_JOBS" && make install)
fi
export PKG_CONFIG_PATH=$deps/lib/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}
export LDFLAGS="${LDFLAGS:-} -Wl,-rpath,$deps/lib"
cd proot
make -C src -j "$BENCH_JOBS" loader.elf build.h
make -C src -j "$BENCH_JOBS" proot
