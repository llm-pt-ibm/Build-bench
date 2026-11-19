#!/bin/bash
# Build recipe for Bazel 8.4.1, as it builds on x86_64: its bootstrap from the
# distribution archive (./compile.sh, as Bazel's docs say), which compiles a
# minimal Bazel and then Bazel itself with it, into output/bazel. It runs from
# the case directory in the environment envs/bazel-power9 (JAVA_HOME: its JDK
# 21), with $BENCH_CACHE_DIR (this run's build state), $BENCH_SHARED_CACHE_DIR
# (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd bazel
export EXTRA_BAZEL_ARGS="--tool_java_runtime_version=local_jdk --jobs=$BENCH_JOBS"
export TMPDIR=$BENCH_CACHE_DIR/tmp   # compile.sh's output base
mkdir -p "$TMPDIR"
bash ./compile.sh
