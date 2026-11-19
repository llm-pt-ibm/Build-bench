#!/bin/bash
# Acceptance test of proot: programs run under it (ptrace), with the paths it
# translates (a bind mount, the working directory), its fake root (-0) and a
# program it starts through its loader. It runs without network on what
# build.sh left in $BENCH_SRC_DIR ($BENCH_CACHE_DIR: scratch space) and passes
# with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/proot
proot=$src/src/proot
[ -x "$proot" ] || { echo "error: the build left no src/proot"; exit 1; }
work=$BENCH_CACHE_DIR/proot-acceptance
rm -rf "$work"; mkdir -p "$work/dir"; echo marker > "$work/dir/file"
export PROOT_TMP_DIR=$work
expect() {   # expect <wanted output> <command...>
  local want=$1 got; shift
  got=$("$@" 2>"$work/err") || { echo "FAIL: $* exited with $?"; cat "$work/err"; exit 1; }
  [ "$got" = "$want" ] || { echo "FAIL: $*: '$got', expected '$want'"; cat "$work/err"; exit 1; }
  echo "ok   $*"
}
expect hello "$proot" /bin/echo hello
expect "marker" "$proot" -b "$work/dir:/mnt/bound" /bin/cat /mnt/bound/file
expect "/mnt/bound" "$proot" -b "$work/dir:/mnt/bound" -w /mnt/bound /bin/sh -c pwd
expect 0 "$proot" -0 /usr/bin/id -u
expect "file" "$proot" -b "$work/dir:/mnt/bound" /bin/ls /mnt/bound
# a shell that starts more programs, each through proot's loader
expect 3 "$proot" /bin/sh -c 'n=0; for i in 1 2 3; do /bin/true && n=$((n + 1)); done; echo $n'
echo "PASS proot"
