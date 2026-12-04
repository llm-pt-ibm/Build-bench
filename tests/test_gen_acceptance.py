"""Tests of dataset/gen_acceptance.py that need no model and no container:
the static checks of a test, and what the model's tools let it read and write."""
import glob
import os
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "dataset"))
from gen_acceptance import Tools, prepare_problems, static_problems  # noqa: E402

# every acceptance test of the benchmark keeps the conventions, and every
# prepare script its own
for path in sorted(glob.glob(os.path.join(ROOT, "acceptance", "*", "*.sh"))):
    check = prepare_problems if path.endswith(".prepare.sh") else static_problems
    errors, _ = check(open(path, errors="replace").read())
    assert not errors, (path, errors)

GOOD = """#!/bin/bash
# Acceptance test of x: its tests pass.
set -euo pipefail
src=$BENCH_SRC_DIR/x
[ -x "$src/x" ] || { echo "error: the build left no x"; exit 1; }
cd "$src" && cargo test --offline   # not curl: a comment may say anything
"""
assert static_problems(GOOD) == ([], [])
errors, _ = static_problems(GOOD.replace("#!/bin/bash\n", ""))
assert any("#!/bin/bash" in e for e in errors), errors
errors, _ = static_problems(GOOD.replace("set -euo pipefail\n", ""))
assert any("pipefail" in e for e in errors), errors
errors, _ = static_problems(GOOD + "curl -sO https://example.org/data\n")
assert any("'curl'" in e for e in errors), errors
errors, _ = static_problems(GOOD + "pip install pytest\ngit clone https://x\n")
assert len(errors) == 2, errors
_, warnings = static_problems(GOOD + "cargo test --manifest-path \"$src/Cargo.toml\"\nctest --test-dir build\n"
                              "grep -q SIGFPE out.txt\n")
assert len(warnings) == 3 and "--no-tests=error" in warnings[1], warnings
print("static checks: OK (every existing acceptance test keeps the conventions)")

# the tools read the package, the acceptance tests and the environment, and
# write only the draft
tmp = tempfile.mkdtemp()
case_dir, tests_dir, envs = (os.path.join(tmp, d) for d in ("data/x", "acceptance/d", "envs/e"))
for d in (case_dir, tests_dir, envs):
    os.makedirs(d)
open(os.path.join(case_dir, "build.sh"), "w").write("make\n")
open(os.path.join(tests_dir, "y.sh"), "w").write("#!/bin/bash\n")
open(os.path.join(tmp, "secret"), "w").write("no\n")


class _Case:
    dir, test, env, name = case_dir, os.path.join(tests_dir, "x.sh"), "e", "x"


import gen_acceptance  # noqa: E402
gen_acceptance.ROOT = tmp
tools = Tools(_Case(), os.path.join(tmp, "draft.sh"), {})
assert "1\tmake" in tools.read_file("build.sh")
assert "#!/bin/bash" in tools.read_file(os.path.join(tests_dir, "y.sh"))
assert tools.read_file("../../secret").startswith("Error") and tools.read_file(os.path.join(tmp, "secret")).startswith("Error")
assert "build.sh" in tools.list_files(".") and tools.list_files("/").startswith("Error")
assert tools.finish("done").startswith("Error")     # nothing checked yet
tools.write_test(GOOD)
assert open(os.path.join(tmp, "draft.sh")).read() == GOOD
tools.checked = (GOOD, None)                         # as check_test leaves it when the test passed
assert tools.finish("done") == "OK"
tools.write_test(GOOD + "true\n")                    # a change after the check needs a new check
assert tools.finish("done").startswith("Error")
print("model tools: OK (they read the package, the tests and the environment, and write only the draft)")

# a prepare script: checked as the test, and part of what check_test passed
from gen_acceptance import prepare_problems  # noqa: E402
PREPARE = """#!/bin/bash
# Fetch googletest 1.17.0 for the project's unit tests.
set -euo pipefail
curl -fsSL https://github.com/google/googletest/archive/refs/tags/v1.17.0.tar.gz | tar xz -C "$BENCH_TEST_ASSETS"
"""
assert prepare_problems(PREPARE) == ([], [])
errors, _ = prepare_problems(PREPARE.replace('"$BENCH_TEST_ASSETS"', "/tmp") + "sudo dnf install -y gtest\n")
assert any("BENCH_TEST_ASSETS" in e for e in errors) and any("'sudo'" in e for e in errors), errors
_, warnings = prepare_problems(PREPARE.replace("refs/tags/v1.17.0", "refs/heads/main"))
assert warnings and "fixed version" in warnings[0], warnings
tools.write_test(GOOD)
tools.write_prepare(PREPARE)
tools.checked = (GOOD, PREPARE)
assert tools.finish("done") == "OK"
tools.write_prepare(PREPARE + "true\n")             # a change of the prepare script needs a new check
assert tools.finish("done").startswith("Error")
tools.write_prepare("")                              # removed
assert not os.path.exists(tools.prepare_draft) and tools.checked is None
print("prepare script: OK (its rules, and a change of it needs a new check)")

# test assets: the lock of what a prepare script fetched, and the state a run checks
os.environ["BENCH_HOME"] = os.path.join(tmp, "home")
sys.path.insert(0, ROOT)
from tools.auto_repair import test_assets  # noqa: E402
test_assets.ACCEPTANCE_DIR = os.path.join(tmp, "acceptance")
os.makedirs(os.path.join(test_assets.ACCEPTANCE_DIR, "d"), exist_ok=True)
assets = test_assets.assets_dir("d", "x")
os.makedirs(os.path.join(assets, "sub"))
open(os.path.join(assets, "sub", "a.txt"), "w").write("a\n")
os.symlink("sub/a.txt", os.path.join(assets, "link"))
fetched = test_assets.digest(assets)
assert fetched == {"sub/a.txt": "87428fc522803d31065e7bce3cf03fe475096631e5e07bbd7a0fde60c4cf25c7",
                   "link": "link:sub/a.txt"}, fetched
lock = test_assets.lock_file("d", "x")
test_assets.write_lock(lock, fetched, "d", "x")
assert test_assets.read_lock(lock) == fetched
changed = dict(fetched, **{"sub/a.txt": "0" * 64, "new": "1" * 64})
del changed["link"]
assert test_assets.differences(fetched, changed) == ["missing: link", "not in the lock: new", "different: sub/a.txt"]
assert test_assets.status("d", "x") == (None, "")                     # no prepare script: nothing to fetch
assert test_assets.test_mounts("d", "x") == ([], {})
open(os.path.join(test_assets.ACCEPTANCE_DIR, "d", "x.prepare.sh"), "w").write(PREPARE)
level, message = test_assets.status("d", "x")
assert level == "FAIL" and "not fetched on this host" in message, message
import hashlib  # noqa: E402
json_state = {"lock_sha256": hashlib.sha256(open(lock, "rb").read()).hexdigest(), "files": 2, "hosts": ["github.com"]}
open(assets + ".json", "w").write(__import__("json").dumps(json_state))
assert test_assets.status("d", "x")[0] == "OK"
open(lock, "a").write("2222  other\n")                                  # the lock changed since the fetch
assert test_assets.status("d", "x")[0] == "FAIL"
assert test_assets.test_mounts("d", "x") == ([(assets, False)], {"BENCH_TEST_ASSETS": assets})
print("test assets: OK (lock written and read, differences, state of the fetch, the test's mount)")
import shutil  # noqa: E402
shutil.rmtree(tmp, ignore_errors=True)
print("\nALL TESTS PASSED")
