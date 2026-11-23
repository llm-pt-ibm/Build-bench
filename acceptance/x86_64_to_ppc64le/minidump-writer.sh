#!/bin/bash
# Acceptance test of minidump-writer: checks, without network, that what build.sh left in
# $BENCH_SRC_DIR works ($BENCH_CACHE_DIR: scratch space, $TEST_PYTHON: the test
# environment's Python). It passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/minidump-writer
# the package's own tests
export CARGO_HOME=$BENCH_CACHE_DIR/cargo
export RUSTFLAGS="-C link-arg=-Wl,--build-id=sha1"   # as build.sh: the tests compare build-ids
cargo test --release --offline --jobs "$BENCH_JOBS" --manifest-path "$src/Cargo.toml"
