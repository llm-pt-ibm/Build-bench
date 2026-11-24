#!/bin/bash
# Acceptance test of Bazel 8.4.1: the bootstrapped output/bazel reports its
# version and builds C++ targets of its own sources offline, and the singlejar
# it built turns a jar the JDK made into one that runs. It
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
[ -x bazel-bin/src/tools/singlejar/singlejar ] || { echo "FAIL: no singlejar built"; exit 1; }
# a Java target would need rules_java's java_tools, which derived/repository_cache
# lacks (and this test has no network): the jar singlejar merges comes from the JDK
singlejar=$PWD/bazel-bin/src/tools/singlejar/singlejar
mkdir -p "$work/hello" && cd "$work/hello"
printf 'public class Hello { public static void main(String[] a) { System.out.println("hello from singlejar"); } }\n' > Hello.java
javac Hello.java && jar cf hello.jar Hello.class
"$singlejar" --output "$work/out.jar" --sources hello.jar --main_class Hello
unzip -l "$work/out.jar" | grep -q "Hello.class" || { echo "FAIL: singlejar's jar lacks Hello.class"; exit 1; }
[ "$(java -jar "$work/out.jar")" = "hello from singlejar" ] || { echo "FAIL: singlejar's jar does not run"; exit 1; }
echo "PASS bazel8"
