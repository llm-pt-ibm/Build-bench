#!/bin/bash
# Build recipe for typst, as it builds on x86_64 (Cargo): the typst CLI and the
# test runner of tests/ (typst-tests), compiled, not run. It runs from the case
# directory in the environment envs/rust-power9, with $BENCH_CACHE_DIR (this
# run's build state), $BENCH_SHARED_CACHE_DIR (caches kept across runs) and
# $BENCH_JOBS.
set -euo pipefail
cd typst
export CARGO_HOME=$BENCH_CACHE_DIR/cargo   # also for the test, which has no network
cargo fetch                                # the crates of the tests too
cargo build --release --locked --jobs "$BENCH_JOBS"
cargo test --release --locked --no-run --jobs "$BENCH_JOBS" -p typst-tests
