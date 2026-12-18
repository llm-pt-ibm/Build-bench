#!/bin/bash
# Acceptance test of rye: what the built rye does without network (it
# registers the environment's Python as a toolchain and lists it, creates a
# project, pins the project to that toolchain, shows the project and bumps its
# version), and the unit tests of the rye program (cargo test). Its integration
# tests download Python and uv, which a test without network cannot; the unit
# test that needs a git checkout is skipped (the case's sources are not one).
# It runs without network on what build.sh left in $BENCH_SRC_DIR
# ($BENCH_CACHE_DIR: scratch space) and passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/rye
bin=$src/target/release/rye
[ -x "$bin" ] || { echo "error: the build left no target/release/rye"; exit 1; }
"$bin" --version | tee "$BENCH_CACHE_DIR/rye-version.txt"
grep -q "^rye 0\.44\.0" "$BENCH_CACHE_DIR/rye-version.txt" || { echo "error: rye --version does not report rye 0.44.0"; exit 1; }

# rye's home and the user's in the scratch space
export RYE_HOME=$BENCH_CACHE_DIR/rye-home HOME=$BENCH_CACHE_DIR/home
rm -rf "$RYE_HOME" "$HOME" "$BENCH_CACHE_DIR/demo"
mkdir -p "$HOME"
py=$(command -v python3)
ver=$("$py" -c 'import platform; print(platform.python_version())')
"$bin" toolchain register "$py"
"$bin" toolchain list | tee "$BENCH_CACHE_DIR/toolchains.txt"
grep -q "^cpython@$ver " "$BENCH_CACHE_DIR/toolchains.txt" || { echo "error: rye does not list the toolchain it registered (cpython@$ver)"; exit 1; }

cd "$BENCH_CACHE_DIR"
"$bin" init --py "$ver" demo
cd demo
grep -q '^name = "demo"' pyproject.toml || { echo "error: rye init wrote no project demo"; exit 1; }
"$bin" pin "cpython@$ver"
grep -Eqx "(cpython@)?$ver" .python-version || { echo "error: rye pin wrote $(cat .python-version), not $ver"; exit 1; }
"$bin" show | tee show.txt
grep -q "^project: demo" show.txt || { echo "error: rye show does not show the project"; exit 1; }
"$bin" version -b minor
[ "$("$bin" version)" = 0.2.0 ] || { echo "error: rye version -b minor did not bump 0.1.0 to 0.2.0"; exit 1; }

# the unit tests of the rye program
cd "$src"
export CARGO_HOME=$BENCH_CACHE_DIR/cargo CARGO_NET_OFFLINE=true
cargo test --release --offline --jobs "$BENCH_JOBS" -p rye --bins -- --skip test_is_inside_git_work_tree_true
echo "PASS rye"
