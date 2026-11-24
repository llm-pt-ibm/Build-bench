#!/bin/bash
# Acceptance test of dealii: the library's quick tests (CTest), which build and
# run small programs against it. It runs without network on what build.sh left
# in $BENCH_SRC_DIR ($BENCH_CACHE_DIR: scratch space) and passes with exit
# status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/dealii
# deal.II's own entry point: its test target sets the quick tests up
# (setup_tests_quick_tests), builds them and runs them; plain ctest in the build
# directory finds none before that
cmake --build "$src/build" --target test
