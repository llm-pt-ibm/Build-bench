#!/bin/bash
# Build recipe for SQLite 3.54.1, as it builds on x86_64 from its source tree
# (autosetup's configure and make): the library, the sqlite3 shell and the
# testfixture of its test suite. It runs from the case directory in the
# environment envs/sqlite-power9, with $BENCH_CACHE_DIR (this run's build
# state), $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd sqlite
# Tcl 8.6's tclConfig.sh, in the environment's lib/ (where a distribution has
# it in /usr/lib): configure's --with-tcl
tcldir=$(dirname "$(find "$(dirname "$(command -v tclsh)")/../lib" -maxdepth 2 -name tclConfig.sh | head -1)")
[ -f Makefile ] || ./configure --with-tcl="$tcldir"
make -j "$BENCH_JOBS" sqlite3 testfixture
