"""Acceptance tests: acceptance/<source>_to_<target>/<package>.sh runs after
every successful build of a recipe case, in a container of the case's build
environment, and the build counts only when it exits with 0; the model can
read it, not change it. It gets BENCH_PACKAGE, BENCH_SRC_DIR (the build copy)
and BENCH_CACHE_DIR. RPM cases on OBS have test packages instead
(obs_acceptance.py)."""
import os
import subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ACCEPTANCE_DIR = os.path.join(ROOT, "acceptance")
RUNNER = os.path.join(ROOT, "scripts", "script_worker", "run.sh")
OUTPUT_KEPT = 200000


def acceptance_test(cfg: dict, package: str):
    if not cfg.get("direction"):
        return None
    path = os.path.join(ACCEPTANCE_DIR, cfg["direction"], f"{package}.sh")
    return path if os.path.isfile(path) else None


def run_acceptance(test: str, env_script: str, workdir: str, env: dict, timeout: int, in_container: dict):
    """Run the test in a Docker container of the case's build environment
    (in_container: cfg, name, env_name and mounts for
    tools/auto_repair/container.py); returns (passed, output)."""
    from tools.auto_repair import container
    c = in_container
    argv = container.command(c["cfg"], c["name"], c["env_name"], c["mounts"], env, workdir,
                             ["bash", RUNNER, workdir, env_script or "", test])
    container.remove(c["cfg"], c["name"])
    run_env = container.runtime_env()
    try:
        proc = subprocess.run(argv, env=run_env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        output = proc.stdout.decode("utf-8", errors="replace")
        passed = proc.returncode == 0
    except subprocess.TimeoutExpired as e:
        output = (e.stdout or b"").decode("utf-8", errors="replace") + f"\nacceptance test timed out after {timeout} s"
        passed = False
        container.remove(c["cfg"], c["name"])
    if len(output) > OUTPUT_KEPT:
        output = output[:OUTPUT_KEPT // 4] + "\n...\n" + output[-3 * OUTPUT_KEPT // 4:]
    return passed, output


def failure_message(test: str, log_path: str, excerpt: str) -> str:
    return (f"Build failed! The package was built, but its acceptance test failed: the framework runs "
            f"{os.path.relpath(test, ROOT)} after every successful build to check that the built software "
            f"works (you can read the test but not change it). The failed log has been updated to: {log_path}\n"
            f"Key lines of the log:\n{excerpt}")
