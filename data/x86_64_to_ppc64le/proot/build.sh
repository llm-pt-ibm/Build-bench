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
# the environment's binutils, not the system's older ones (binutils 2.30): their
# objdump cannot read cli.o as the environment's compiler writes it, and their
# strip rewrites the loader's first segment to address 0, which crashes it
m=$(gcc -dumpmachine)
tools="OBJCOPY=$m-objcopy OBJDUMP=$m-objdump STRIP=$m-strip"
make -C src -j "$BENCH_JOBS" $tools loader.elf build.h
make -C src -j "$BENCH_JOBS" $tools proot
