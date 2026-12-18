#!/bin/bash
# Build recipe for reprozip (it traces a program's system calls with ptrace to
# pack the files and environment it uses), as it builds on x86_64: the reprozip
# package's C extension (reprozip._pytracer, the tracer) built in place with
# setuptools, as the distribution builds it. It runs from the case directory in
# the environment envs/py-power9, with $BENCH_CACHE_DIR (this run's build
# state), $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd reprozip/reprozip
python setup.py build_ext --inplace
