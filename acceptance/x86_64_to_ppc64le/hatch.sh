#!/bin/bash
# Acceptance test of hatch: its test suite (tests/) passes with the hatch that
# build.sh installed, without the tests that need the network or that fail in
# a build container on any architecture (as openSUSE's package runs them); and
# the suite still has every test of the original sources (hatch.prepare.sh
# fetches them): a fix may skip a test that cannot run here, not delete it. It
# runs without network on what build.sh left in $BENCH_SRC_DIR
# ($BENCH_CACHE_DIR: scratch space, $BENCH_TEST_ASSETS: the original sources)
# and passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/hatch
venv=$BENCH_CACHE_DIR/venv
[ -x "$venv/bin/hatch" ] || { echo "error: the build left no hatch in $venv"; exit 1; }
export PATH=$venv/bin:$PATH LANG=C.UTF-8
unset SOURCE_DATE_EPOCH   # the tests set their own
export UV_OFFLINE=1
donttest="(test_install and test_already_installed_update_prompt)"
donttest+=" or (test_install and test_already_installed_update_flag)"
donttest+=" or (test_install and test_all)"
donttest+=" or test_workspace_member_features or test_workspace_library_with_plugins"
donttest+=" or test_workspace_multi_service_application or test_workspace_documentation_generation"
donttest+=" or test_workspace_development_workflow or test_workspace_overrides_matrix_conditional_members"
donttest+=" or test_workspace_overrides_combined_conditions"
# the container has no git (TestTemplate *_default_git), and building projects
# needs hatchling from the network through uv (test_build TestBuildAll,
# test_other_backend_show): they fail the same way on x86_64 here
donttest+=" or test_name_default_git or test_email_default_git"
donttest+=" or (TestBuildAll and (test_default or test_explicit_targets or test_explicit_directory or test_virtual_root))"
donttest+=" or test_other_backend_show"

# the tests of the original sources, by their pytest ids, against those of the tree
orig=$BENCH_CACHE_DIR/hatch-original
rm -rf "$orig"; mkdir -p "$orig"
tar -xzf "$BENCH_TEST_ASSETS/hatch-v1.18.0.tar.gz" -C "$orig" --strip-components=1
collect() { (cd "$1" && "$venv/bin/python" -m pytest -p no:cacheprovider -p no:xdist --collect-only -q tests) \
              | grep '::' | sort -u; }
collect "$orig" > "$BENCH_CACHE_DIR/tests-original.txt"
collect "$src" > "$BENCH_CACHE_DIR/tests-tree.txt"
missing=$(comm -23 "$BENCH_CACHE_DIR/tests-original.txt" "$BENCH_CACHE_DIR/tests-tree.txt")
echo "tests: $(wc -l < "$BENCH_CACHE_DIR/tests-original.txt") in the original sources, $(wc -l < "$BENCH_CACHE_DIR/tests-tree.txt") in the tree"
if [ -n "$missing" ]; then
  echo "error: $(wc -l <<< "$missing") tests of the original sources are gone (skip a test, do not delete it):"
  head -20 <<< "$missing"
  exit 1
fi

cd "$src"
"$venv/bin/python" -m pytest -p no:cacheprovider -n "$BENCH_JOBS" -q -k "not ($donttest)" tests
echo "PASS hatch"
