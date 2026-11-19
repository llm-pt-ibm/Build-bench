#!/bin/bash
# Acceptance test of hatch: its test suite (tests/) passes with the hatch that
# build.sh installed, without the tests that need the network or that fail in
# a build container on any architecture (as openSUSE's package runs them). It
# runs without network on what build.sh left in $BENCH_SRC_DIR
# ($BENCH_CACHE_DIR: scratch space) and passes with exit status 0.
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
cd "$src"
"$venv/bin/python" -m pytest -p no:cacheprovider -n "$BENCH_JOBS" -q -k "not ($donttest)" tests
echo "PASS hatch"
