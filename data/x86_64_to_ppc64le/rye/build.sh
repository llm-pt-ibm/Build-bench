#!/bin/bash
# Build recipe for rye (a Python project and package manager, from Astral), as
# it builds on x86_64: Cargo with the crates vendored for it (../vendor) and
# the SPDX license list its license crate embeds (../licenses), unpacked into
# the sources as the distribution does. It runs from the case directory in the
# environment envs/rust-power9, with $BENCH_CACHE_DIR (this run's build state),
# $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd rye
cp -a ../vendor/Cargo.lock .
cp -a ../vendor/.cargo .
ln -sfn ../vendor/vendor vendor
lic=vendor/license-3.6.0+3.26.0/license-list-data
[ -e "$lic/json" ] || { mkdir -p "$lic" && cp -a ../licenses/. "$lic/"; }
export CARGO_HOME=$BENCH_CACHE_DIR/cargo CARGO_NET_OFFLINE=true
cd rye
cargo build --release --offline --jobs "$BENCH_JOBS"
