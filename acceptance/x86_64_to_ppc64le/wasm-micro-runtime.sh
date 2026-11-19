#!/bin/bash
# Acceptance test of wasm-micro-runtime: iwasm runs three WASI programs of the
# project's tests/standalone and their output is the one of an x86_64 build
# (WAMR 2.4.5, default options). It runs without network on what build.sh left
# in $BENCH_SRC_DIR ($BENCH_CACHE_DIR: scratch space) and passes with exit
# status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/wasm-micro-runtime
iwasm=$src/product-mini/platforms/linux/build/iwasm
[ -x "$iwasm" ] || { echo "error: the build left no iwasm"; exit 1; }

fail=0
check() {   # <dir> <module> <md5 of its output on x86_64> [args]
  local dir=$1 module=$2 want=$3; shift 3
  local out got
  out=$(cd "$src/tests/standalone/$dir" && timeout 300 "$iwasm" "$module" "$@" 2>&1) || true
  got=$(printf '%s\n' "$out" | md5sum | cut -d' ' -f1)
  if [ "$got" = "$want" ]; then
    echo "ok   $module $*"
  else
    echo "FAIL $module $*: output differs from x86_64's"; printf '%s\n' "$out" | head -5
    fail=1
  fi
}
check fasta fasta.wasm 60cbd78a7793bcc8032ef153b4a37b56 1000
check binary-trees binary_trees.wasm 286ec7fe04de6ab487aba9a9f4d9e74b 14
check fannkuch-redux fannkuch_redux.wasm 323202fa3c20601a3e135f4e04d8e1eb 10
[ $fail = 0 ] && echo "PASS wasm-micro-runtime"
exit $fail
