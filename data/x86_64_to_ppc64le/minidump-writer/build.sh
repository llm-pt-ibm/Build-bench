#!/bin/bash
# Build recipe for minidump-writer, as it builds on x86_64 (make new-case wrote it
# for Cargo). It runs from the case directory in the environment envs/rust-power9,
# with $BENCH_CACHE_DIR (this run's build state), $BENCH_SHARED_CACHE_DIR
# (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd minidump-writer
export CARGO_HOME=$BENCH_CACHE_DIR/cargo   # also for the test, which has no network
# a GNU build-id in every binary, which a distribution's gcc links by default and
# the environment's does not (the crate's tests compare it: .cargo/config.toml)
export RUSTFLAGS="-C link-arg=-Wl,--build-id=sha1"
cargo fetch                                # the crates of the tests too
cargo build --release --jobs "$BENCH_JOBS"
