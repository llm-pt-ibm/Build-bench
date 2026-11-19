#!/bin/bash
# Acceptance test of libco: a program linked with the built libcolib.a switches
# between coroutines many times and checks that each one keeps its locals, its
# floating-point values and its stack across the switches, and an example of the
# project runs. It runs without network on what build.sh left in $BENCH_SRC_DIR
# ($BENCH_CACHE_DIR: scratch space) and passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/libco
lib=$src/build/libcolib.a
[ -f "$lib" ] || { echo "error: the build left no build/libcolib.a"; exit 1; }
[ -x "$src/build/example_closure" ] || { echo "error: the build left no example_closure"; exit 1; }

work=$BENCH_CACHE_DIR/libco-acceptance
rm -rf "$work"; mkdir -p "$work"
cat > "$work/switch.cpp" <<'CPP'
#include <cstdio>
#include <cstring>
#include "co_routine.h"

static int order[64], n_order = 0;
struct Arg { int id; long checksum; int done; };

static long deep(int depth, long acc) {   // uses the coroutine's stack
    char buf[256];
    memset(buf, depth & 0xff, sizeof buf);
    if (depth == 0) return acc + buf[17];
    co_yield_ct();
    return deep(depth - 1, acc + buf[depth % 256]);
}

static void *routine(void *p) {
    Arg *a = static_cast<Arg *>(p);
    long local = 1000 * a->id;
    double f = 0.5 * a->id;
    for (int i = 0; i < 8; ++i) {
        order[n_order++] = a->id;
        local += i;
        f *= 1.5;
        co_yield_ct();
    }
    a->checksum = local + (long)(f * 1000) + deep(16, 0);
    a->done = 1;   // resuming a finished coroutine is not allowed
    return nullptr;
}

int main() {
    Arg a1 = {1, 0, 0}, a2 = {2, 0, 0};
    stCoRoutine_t *c1, *c2;
    co_create(&c1, nullptr, routine, &a1);
    co_create(&c2, nullptr, routine, &a2);
    for (int i = 0; i < 100 && !(a1.done && a2.done); ++i) {
        if (!a1.done) co_resume(c1);
        if (!a2.done) co_resume(c2);
    }
    if (!a1.done || !a2.done) { printf("the coroutines did not finish\n"); return 1; }
    for (int i = 0; i < 16; ++i)
        if (order[i] != 1 + (i % 2)) { printf("wrong order at %d: %d\n", i, order[i]); return 1; }
    // locals 1000*id + 0+...+7, f = 0.5*id * 1.5^8, deep(16) = 16+...+1
    long want1 = 1000 + 28 + 12814 + 136;
    long want2 = 2000 + 28 + 25628 + 136;
    printf("checksums %ld %ld (expected %ld %ld)\n", a1.checksum, a2.checksum, want1, want2);
    co_release(c1); co_release(c2);
    return a1.checksum == want1 && a2.checksum == want2 ? 0 : 1;
}
CPP
"${CXX:-g++}" -std=gnu++17 -O2 -I"$src" "$work/switch.cpp" "$lib" -lpthread -ldl -o "$work/switch"
"$work/switch"
# an example of the project: closures run in coroutines
timeout 60 "$src/build/example_closure" > "$work/closure.out"
grep -q . "$work/closure.out" || { echo "error: example_closure printed nothing"; exit 1; }
echo "PASS libco"
