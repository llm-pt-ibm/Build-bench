#!/bin/bash
# Acceptance test of Bazel 8.4.1: the bootstrapped output/bazel reports its
# version and builds C++ and Java targets of its own sources offline (as the
# bootstrap does), and the singlejar it built packs the Java target's jar. It
# runs without network on what build.sh left in $BENCH_SRC_DIR
# ($BENCH_CACHE_DIR: scratch space) and passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/bazel
bazel=$src/output/bazel
[ -x "$bazel" ] || { echo "error: the build left no output/bazel"; exit 1; }
work=$BENCH_CACHE_DIR/bazel8-acceptance
rm -rf "$work"; mkdir -p "$work"; cd "$work"
root=$work/root
trap '"$bazel" --output_user_root="$root" shutdown >/dev/null 2>&1 || true' EXIT
"$bazel" --version | tee version.txt
grep -q "^bazel 8.4.1" version.txt || { echo "FAIL: not bazel 8.4.1"; exit 1; }
# offline, as the bootstrap builds (scripts/bootstrap/bootstrap.sh): the new
# Bazel builds C++ and Java targets of its own sources, with the repository
# cache the distribution archive carries
cp -a "$src" "$work/src"
cd "$work/src"
flags=(--repository_cache=derived/repository_cache --repo_contents_cache=
       --repo_env=BAZEL_HTTP_RULES_URLS_AS_DEFAULT_CANONICAL_ID=0
       --override_repository="$(cat derived/maven/MAVEN_CANONICAL_REPO_NAME)=$PWD/derived/maven"
       --extra_toolchains=@rules_python//python:autodetecting_toolchain
       --@rules_python//python/config_settings:exec_tools_toolchain=disabled
       --enable_bzlmod --lockfile_mode=off --spawn_strategy=standalone --nojava_header_compilation
       --java_runtime_version=local_jdk --java_language_version=21
       --tool_java_runtime_version=local_jdk --tool_java_language_version=21
       --cxxopt=-std=c++17 --host_cxxopt=-std=c++17 --jobs="$BENCH_JOBS")
"$bazel" --output_user_root="$root" build "${flags[@]}" //src/main/cpp/util:util //src/tools/singlejar:singlejar
"$bazel" --output_user_root="$root" build "${flags[@]}" //src/java_tools/buildjar/java/com/google/devtools/build/buildjar/jarhelper
[ -x bazel-bin/src/tools/singlejar/singlejar ] || { echo "FAIL: no singlejar built"; exit 1; }
bazel-bin/src/tools/singlejar/singlejar --output "$work/out.jar" --sources bazel-bin/src/java_tools/buildjar/java/com/google/devtools/build/buildjar/jarhelper/libjarhelper.jar
unzip -l "$work/out.jar" | grep -q "JarHelper.class" || { echo "FAIL: singlejar's jar lacks JarHelper.class"; exit 1; }
echo "PASS bazel8"
