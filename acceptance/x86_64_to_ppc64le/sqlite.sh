#!/bin/bash
# Acceptance test of SQLite: its developers' test target (make devtest: the
# veryquick Tcl tests and fuzzcheck, in two build configurations, through
# testrunner.tcl), as openSUSE's package runs it, without the ASan jobs. It
# runs without network on what build.sh left in $BENCH_SRC_DIR
# ($BENCH_CACHE_DIR: scratch space) and passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/sqlite
[ -x "$src/sqlite3" ] && [ -x "$src/testfixture" ] || { echo "error: the build left no sqlite3 or testfixture"; exit 1; }
cd "$src"
echo 'select sqlite_version();' | ./sqlite3
# testfixture is the tclsh of the tests: a tclsh with the sqlite3 package, as a
# distribution's has it installed (else testrunner.tcl restarts itself in it).
# The AddressSanitizer jobs (fuzzcheck-asan) are left out with the anti-pattern
# ~asan, as openSUSE leaves out ~ubsan for old compilers: on ppc64le ASan
# reexecutes itself with personality(ADDR_NO_RANDOMIZE), which the build
# container's seccomp filter refuses, whatever the package.
if ! make devtest TCLSH_CMD="$src/testfixture" TSTRNNR_OPTS="--jobs $BENCH_JOBS ~asan"; then
  # the failed tests, from the runner's log
  [ -f testrunner.log ] && awk '/^### /{p=/\(failed\)/} p' testrunner.log | head -60
  exit 1
fi
echo "PASS sqlite"
