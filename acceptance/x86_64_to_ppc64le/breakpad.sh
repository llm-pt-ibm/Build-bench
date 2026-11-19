#!/bin/bash
# Acceptance test of breakpad: a program linked with the built client library
# crashes and writes a minidump; dump_syms makes its symbols, and
# minidump_stackwalk reads the dump and walks the crashed thread's stack back
# through the crashing function to main. It runs without network on what
# build.sh left in $BENCH_SRC_DIR ($BENCH_CACHE_DIR: scratch space) and passes
# with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/breakpad
client=$src/src/client/linux/libbreakpad_client.a
dump_syms=$src/src/tools/linux/dump_syms/dump_syms
stackwalk=$src/src/processor/minidump_stackwalk
for f in "$client" "$dump_syms" "$stackwalk"; do
  [ -e "$f" ] || { echo "error: the build left no ${f#$src/}"; exit 1; }
done
work=$BENCH_CACHE_DIR/breakpad-acceptance
rm -rf "$work"; mkdir -p "$work/dumps"; cd "$work"
cat > crash.cc <<'CC'
#include <cstdio>
#include "client/linux/handler/exception_handler.h"
static bool written(const google_breakpad::MinidumpDescriptor &d, void *, bool ok) {
  printf("minidump %s\n", d.path());
  return ok;
}
__attribute__((noinline)) void crash_here(volatile int *p) { *p = 42; }
__attribute__((noinline)) void caller(volatile int *p) { crash_here(p); printf("not reached\n"); }
int main(int argc, char **argv) {
  google_breakpad::MinidumpDescriptor where(argv[1]);
  google_breakpad::ExceptionHandler handler(where, nullptr, written, nullptr, true, -1);
  caller(nullptr);
  return 0;
}
CC
"${CXX:-g++}" -g -O0 -fno-omit-frame-pointer -I"$src/src" crash.cc "$client" -lpthread -o crash
./crash dumps > crash.out 2>&1 || true
cat crash.out
dump=$(ls dumps/*.dmp 2>/dev/null | head -1)
[ -n "$dump" ] || { echo "FAIL: no minidump written"; exit 1; }
"$dump_syms" crash > crash.sym
id=$(head -1 crash.sym | awk '{print $4}')
mkdir -p "symbols/crash/$id"; mv crash.sym "symbols/crash/$id/"
"$stackwalk" "$dump" symbols > stack.txt 2> stackwalk.log || { tail stackwalk.log; echo "FAIL: minidump_stackwalk failed"; exit 1; }
sed -n '/^Crash reason/,/^Thread 1/p' stack.txt | head -40
grep -q "^Crash reason:  SIGSEGV" stack.txt || { echo "FAIL: the dump does not show the SIGSEGV"; exit 1; }
crashed=$(sed -n '/(crashed)/,/^Thread [0-9]/p' stack.txt)
for fn in crash_here caller main; do
  grep -q "crash!$fn" <<< "$crashed" || { echo "FAIL: $fn is not on the crashed thread's stack"; exit 1; }
done
echo "PASS breakpad"
