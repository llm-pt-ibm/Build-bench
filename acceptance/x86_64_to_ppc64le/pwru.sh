#!/bin/bash
# Acceptance test of pwru: the binary runs on this machine (it reports its
# version and options), and the unit tests of its Go packages pass, which
# compile against the eBPF objects that bpf2go generated for the build. Tracing
# itself needs privileges a build container lacks. It runs without network on
# what build.sh left in $BENCH_SRC_DIR ($BENCH_CACHE_DIR: scratch space) and
# passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/pwru
[ -x "$src/pwru" ] || { echo "error: the build left no pwru"; exit 1; }
"$src/pwru" --version
help=$("$src/pwru" --help 2>&1 || true)
grep -q -- "--filter-func" <<< "$help" || { echo "error: pwru --help shows no options"; printf '%s\n' "$help" | head; exit 1; }
export GOPATH=$BENCH_CACHE_DIR/go GOCACHE=$BENCH_CACHE_DIR/go-build GOPROXY=off \
  "GOFLAGS=-modcacherw -tags=netgo"   # as build.sh
# internal/libpcap needs cgo, which the environment's Go leaves off by default
# (its Makefile sets CGO_ENABLED=1 for the build)
export CGO_ENABLED=1
cd "$src"
go test $(go list ./... | grep -v /test-app)
echo "PASS pwru"
