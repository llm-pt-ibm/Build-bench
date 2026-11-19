#!/bin/bash
# Acceptance test of typst: its test suite (tests/: 3684 documents, each
# compared with its reference rendering, SVG and PDF output) passes, with the
# suite, the references and the test runner as released (typst 0.15.1). It runs
# without network on what build.sh left in $BENCH_SRC_DIR ($BENCH_CACHE_DIR:
# scratch space) and passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/typst
[ -x "$src/target/release/typst" ] || { echo "error: the build left no target/release/typst"; exit 1; }
# the tests decide, not edits of them: tests/suite, tests/ref, tests/skip.txt,
# tests/src and tests/Cargo.toml as released
sum=$(cd "$src/tests" && find suite ref skip.txt src Cargo.toml -type f -print0 | LC_ALL=C sort -z \
      | xargs -0 md5sum | md5sum | cut -d' ' -f1)
[ "$sum" = 5075a89d83cea199aee717aaf86cadf6 ] || { echo "error: the test suite, its references or its runner were changed"; exit 1; }
export CARGO_HOME=$BENCH_CACHE_DIR/cargo
cd "$src"
cargo test --release --locked --offline --jobs "$BENCH_JOBS" -p typst-tests
echo "PASS typst"
