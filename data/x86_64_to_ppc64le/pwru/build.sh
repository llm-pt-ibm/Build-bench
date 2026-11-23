#!/bin/bash
# Build recipe for pwru, as it builds on x86_64 (its Makefile: a static libpcap,
# the eBPF program compiled with clang and embedded by bpf2go, then the Go
# binary). It runs from the case directory in the environment envs/pwru-power9,
# with $BENCH_CACHE_DIR (this run's build state), $BENCH_SHARED_CACHE_DIR
# (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd pwru
# netgo: Go's own DNS resolver, as pwru links statically (libpcap) and the
# glibc of the environment (2.28) has res_search in libresolv, not in libc
# (pwru's release builds use a newer glibc)
export GOPATH=$BENCH_CACHE_DIR/go GOCACHE=$BENCH_CACHE_DIR/go-build "GOFLAGS=-modcacherw -tags=netgo"
make pwru
