#!/bin/bash
# Build recipe for breakpad, as it builds on x86_64 (autotools): the client
# library, the processor (minidump_stackwalk) and the tools (dump_syms).
# linux-syscall-support (LSS), which DEPS puts in src/third_party/lss, comes as
# a second source. It runs from the case directory in the environment
# envs/c-power9, with $BENCH_CACHE_DIR (this run's build state),
# $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
[ -f breakpad/src/third_party/lss/linux_syscall_support.h ] || cp -a lss breakpad/src/third_party/lss
cd breakpad
# the stackwalk tools also link the fast source line resolver: with GCC 16,
# source_line_resolver_base.o emits the inline module factory, which needs its
# vtable (on any architecture)
python3 - <<'PYEOF'
import re
s = open("Makefile.in").read()
for tool in ("microdump", "minidump"):
    block = re.search(r"^src_processor_%s_stackwalk_LDADD = .*\\\n(?:\t.*\\\n)*" % tool, s, re.M).group(0)
    if "fast_source_line_resolver.o" not in block:
        basic = "\tsrc/processor/basic_source_line_resolver.o \\\n"
        s = s.replace(block, block.replace(basic, basic + "\tsrc/processor/fast_source_line_resolver.o \\\n", 1), 1)
open("Makefile.in", "w").write(s)
PYEOF
[ -f Makefile ] || ./configure
make -j "$BENCH_JOBS"
