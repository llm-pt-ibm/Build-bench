#!/bin/bash
# Acceptance test of uftrace: it records a program built with -pg (the
# functions, their nesting and calls) and replays it, and its unit tests
# (make unittest) pass. It runs without network on what build.sh left in
# $BENCH_SRC_DIR ($BENCH_CACHE_DIR: scratch space) and passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/uftrace
[ -x "$src/uftrace" ] || { echo "error: the build left no uftrace"; exit 1; }
[ -f "$src/libmcount/libmcount.so" ] || { echo "error: the build left no libmcount/libmcount.so"; exit 1; }

work=$BENCH_CACHE_DIR/uftrace-acceptance
rm -rf "$work"; mkdir -p "$work"; cd "$work"
cat > prog.c <<'C'
#include <stdio.h>
__attribute__((noinline)) int leaf(int x) { return x * 2; }
__attribute__((noinline)) int middle(int x) { return leaf(x) + leaf(x + 1); }
int main(void) {
    int s = 0;
    for (int i = 0; i < 3; i++) s += middle(i);
    printf("%d\n", s);
    return 0;
}
C
"${CC:-gcc}" -O0 -pg -o prog prog.c
"$src/uftrace" record --libmcount-path="$src/libmcount" -d data ./prog
"$src/uftrace" replay -d data | tee replay.txt
grep -q "main()" replay.txt || { echo "error: main is not in the replay"; exit 1; }
[ "$(grep -c 'middle(' replay.txt)" -eq 3 ] || { echo "error: 3 calls of middle expected"; exit 1; }
[ "$(grep -c 'leaf();' replay.txt)" -eq 6 ] || { echo "error: 6 calls of leaf expected"; exit 1; }

make -C "$src" -j "$BENCH_JOBS" unittest
echo "PASS uftrace"
