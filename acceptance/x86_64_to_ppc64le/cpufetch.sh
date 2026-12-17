#!/bin/bash
# Acceptance test of cpufetch: the built cpufetch runs on the build host and
# recognizes its CPU (on the benchmark's, a POWER processor; on x86_64, where
# the case is checked as it is, the vendor /proc/cpuinfo names).
set -uo pipefail
bin=$BENCH_SRC_DIR/cpufetch/cpufetch
[ -x "$bin" ] || { echo "error: the build left no cpufetch"; exit 1; }
"$bin" --version || { echo "error: cpufetch --version failed"; exit 1; }
out=$("$bin" 2>&1); rc=$?
echo "$out"
[ $rc -eq 0 ] || { echo "error: cpufetch exited with status $rc"; exit 1; }
case $(uname -m) in
  ppc64le) want=power ;;
  x86_64) case $(sed -n 's/^vendor_id[[:space:]]*: //p' /proc/cpuinfo | head -1) in
            GenuineIntel) want=intel ;;
            AuthenticAMD) want=amd ;;
            *) echo "error: an x86_64 vendor this test does not know"; exit 1 ;;
          esac ;;
  *) echo "error: no expected processor for a $(uname -m) build host"; exit 1 ;;
esac
grep -qi "$want" <<< "$out" || { echo "error: cpufetch did not report a $want processor"; exit 1; }
echo "PASS cpufetch"
