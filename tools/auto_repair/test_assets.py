"""Test assets: what an acceptance test needs from the network, fetched once.

An acceptance test runs without network, so that its verdict is the same on
any host and at any time. When it needs something the build does not leave
(a test framework's sources, test data, a root file system), the case's
acceptance/<direction>/<case>.prepare.sh fetches it, with the network of the
builds (the framework's proxy, which logs every connection), into the case's
assets directory, BENCH_HOME/test-assets/<direction>/<case>, outside the
model's workspace. The test gets it read-only as $BENCH_TEST_ASSETS.

The sha256 of every file fetched is kept in
acceptance/<direction>/<case>.assets.lock (commit it, as an environment's
build.lock): `make prepare-test` on another host must fetch the same files,
or it fails. The prepare script must fetch fixed versions (a tag, a commit,
a checksum), never "the latest"."""
import hashlib
import json
import os
import shutil
import subprocess
import time

from tools.auto_repair.paths import bench_home

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ACCEPTANCE_DIR = os.path.join(ROOT, "acceptance")
RUNNER = os.path.join(ROOT, "scripts", "script_worker", "run.sh")
PREPARE_TIMEOUT = 3600
LOCK_HEADER = ("# sha256 of the files acceptance/{direction}/{case}.prepare.sh fetches, written by\n"
               "# make prepare-test; a setup on another host must fetch the same (commit this file)\n")


def prepare_script(direction: str, case: str):
    path = os.path.join(ACCEPTANCE_DIR, direction, f"{case}.prepare.sh")
    return path if os.path.isfile(path) else None


def lock_file(direction: str, case: str) -> str:
    return os.path.join(ACCEPTANCE_DIR, direction, f"{case}.assets.lock")


def assets_dir(direction: str, case: str) -> str:
    return os.path.join(bench_home(), "test-assets", direction, case)


def _state_file(direction: str, case: str) -> str:
    return assets_dir(direction, case) + ".json"


def digest(directory: str) -> dict:
    """{path relative to directory: sha256} of its files; a symbolic link is
    recorded by its target."""
    out = {}
    for top, dirs, files in os.walk(directory):
        dirs.sort()
        for name in sorted(files) + [d for d in dirs if os.path.islink(os.path.join(top, d))]:
            path = os.path.join(top, name)
            rel = os.path.relpath(path, directory)
            if os.path.islink(path):
                out[rel] = "link:" + os.readlink(path)
                continue
            h = hashlib.sha256()
            with open(path, "rb") as f:
                for block in iter(lambda: f.read(1 << 20), b""):
                    h.update(block)
            out[rel] = h.hexdigest()
    return out


def read_lock(path: str) -> dict:
    out = {}
    with open(path) as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                value, rel = line.rstrip("\n").split("  ", 1)
                out[rel] = value
    return out


def write_lock(path: str, digests: dict, direction: str, case: str) -> None:
    with open(path, "w") as f:
        f.write(LOCK_HEADER.format(direction=direction, case=case))
        for rel in sorted(digests):
            f.write(f"{digests[rel]}  {rel}\n")


def differences(expected: dict, actual: dict, limit: int = 10) -> list:
    """What differs between the files of a lock and those fetched, one line each."""
    out = [f"missing: {p}" for p in sorted(set(expected) - set(actual))]
    out += [f"not in the lock: {p}" for p in sorted(set(actual) - set(expected))]
    out += [f"different: {p}" for p in sorted(set(expected) & set(actual)) if expected[p] != actual[p]]
    return out[:limit] + ([f"... and {len(out) - limit} more"] if len(out) > limit else [])


def status(direction: str, case: str) -> tuple:
    """(level, message): None when the case has no prepare script; OK when its
    assets are there as the lock says; FAIL with what to do otherwise."""
    script = prepare_script(direction, case)
    if not script:
        return None, ""
    lock, state_path = lock_file(direction, case), _state_file(direction, case)
    rel = os.path.relpath(lock, ROOT)
    if not os.path.isfile(lock):
        return "FAIL", f"no {rel}: make prepare-test CASE={case} fetches the test's assets and writes it"
    try:
        with open(state_path) as f:
            state = json.load(f)
    except (OSError, ValueError):
        return "FAIL", f"the test's assets are not fetched on this host: make prepare-test CASE={case}"
    with open(lock, "rb") as f:
        lock_sha = hashlib.sha256(f.read()).hexdigest()
    if state.get("lock_sha256") != lock_sha:
        return "FAIL", f"{rel} changed since the assets were fetched: make prepare-test CASE={case}"
    return "OK", (f"test assets in {assets_dir(direction, case)} ({state.get('files', '?')} files, "
                  f"as {rel} says; fetched from {', '.join(state.get('hosts') or []) or 'no host'})")


def run_prepare(case_dir: str, cfg: dict, script: str, assets: str, run_dir: str) -> tuple:
    """Run a prepare script in the case's build container, with the builds'
    network, into a fresh `assets` directory: (ok, message, hosts reached)."""
    from tools.auto_repair import build_env, container
    from tools.auto_repair.case_type import case_environment
    from tools.auto_repair.paths import env_dir
    case = os.path.basename(os.path.normpath(case_dir))
    env_name = case_environment(case_dir) or ""
    problem = container.check(cfg, env_name)
    if problem:
        return False, problem, []
    for path in (assets, run_dir):
        shutil.rmtree(path, ignore_errors=True)
        os.makedirs(path)
    net = container.build_network(cfg, env_name, run_dir)
    env = {"BENCH_PACKAGE": case, "BENCH_SRC_DIR": case_dir, "BENCH_TEST_ASSETS": assets,
           "BENCH_JOBS": str(cfg["script"]["jobs"]), "BENCH_ENV_DIR": env_dir(env_name) if env_name else ""}
    name = container.name(cfg, case, "prepare")
    argv = net["wrapper"] + container.command(
        cfg, name, env_name,
        [(case_dir, False), (assets, True), (script, False)] + container.framework_mounts(env_name) + net["mounts"],
        dict(env, **net["env"]), assets,
        ["bash", RUNNER, assets, build_env.env_script(env_name) if env_name else "", script],
        network=net["network"])
    log = os.path.join(run_dir, "prepare.log")
    container.remove(cfg, name)
    try:
        with open(log, "w") as f:
            code = subprocess.run(argv, env=container.runtime_env(), stdin=subprocess.DEVNULL, stdout=f,
                                  stderr=subprocess.STDOUT, timeout=PREPARE_TIMEOUT).returncode
    except subprocess.TimeoutExpired:
        container.remove(cfg, name)
        return False, f"the prepare script took more than {PREPARE_TIMEOUT} s (log: {log})", []
    hosts = container.network_log(run_dir)["reached"]
    with open(log, errors="replace") as f:
        tail = "".join(f.readlines()[-25:])
    if code != 0:
        return False, f"the prepare script failed (exit {code}; log: {log}):\n{tail}", hosts
    return True, tail, hosts


def prepare(case_dir: str, cfg: dict, update_lock: bool = False, check_lock: bool = True) -> tuple:
    """Fetch the case's test assets: run its prepare script into a fresh
    assets directory and compare what it fetched with the lock (write the lock
    when there is none, or with update_lock). (ok, message)."""
    case = os.path.basename(os.path.normpath(case_dir))
    direction = cfg["direction"]
    script = prepare_script(direction, case)
    if not script:
        return True, f"{case} has no acceptance/{direction}/{case}.prepare.sh: nothing to fetch"
    assets = assets_dir(direction, case)
    if os.path.exists(_state_file(direction, case)):
        os.remove(_state_file(direction, case))
    ok, message, hosts = run_prepare(case_dir, cfg, script, assets, assets + ".run")
    if not ok:
        return False, message
    fetched = digest(assets)
    lock = lock_file(direction, case)
    rel = os.path.relpath(lock, ROOT)
    if os.path.isfile(lock) and check_lock and not update_lock:
        diff = differences(read_lock(lock), fetched)
        if diff:
            return False, (f"what the prepare script fetched differs from {rel} (the script must fetch fixed "
                           f"versions; UPDATE=1 writes the lock again):\n" + "\n".join(diff))
        what = f"as {rel} says"
    elif check_lock:
        write_lock(lock, fetched, direction, case)
        what = f"wrote {rel}: commit it"
    else:
        what = "not compared with the lock"
    lock_sha = None
    if check_lock:
        with open(lock, "rb") as f:
            lock_sha = hashlib.sha256(f.read()).hexdigest()
    with open(_state_file(direction, case), "w") as f:
        json.dump({"lock_sha256": lock_sha, "files": len(fetched), "hosts": hosts,
                   "time": time.strftime("%Y-%m-%d %H:%M:%S")}, f, indent=1)
    return True, f"fetched {len(fetched)} files into {assets} from {', '.join(hosts) or 'no host'}; {what}"


def test_mounts(direction: str, case: str) -> tuple:
    """(mounts, env) the acceptance test gets for the case's assets: none when
    it has no prepare script."""
    if not prepare_script(direction, case):
        return [], {}
    assets = assets_dir(direction, case)
    return [(assets, False)], {"BENCH_TEST_ASSETS": assets}
