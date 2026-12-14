"""Where a run keeps its files.

While a run runs, client.py writes at the top of the result and log directories
(bench_config.run_paths) files named after their package: <package>_result.json
and _result.txt, <package>.log, <package>_status.json and
<package>_attempt<n>_messages.json; server.py writes <package>_diff.log to
BENCH_DIFF_LOG_DIR. When the run ends, or is stopped, archive() moves them into
the run's directory, a directory for each package:

  result_text_res/<direction>/<run>/<package>/result.json, result.txt
  result_log_res/<direction>/<run>/config.yaml, global.log, pilot_<run>.log
  result_log_res/<direction>/<run>/<package>/agent.log, status.json,
      attempt<n>_messages.json, diff.log,
      build.log, acceptance.log, acceptance.status, network.log

The last four are the stage's logs of the package's last build in the run,
which its next build overwrites. Runs archived before 2026-12-11 have the files
of all their packages at the top of the run's directory, under the names they
had while the run ran: find(), package_files(), attempt_files() and
attempt_packages() read both layouts, and regroup() moves such a run's files
into a directory for each package.

  python -m tools.auto_repair.run_files archive <config> <run> [file...]
      the run that just ended (scripts/run_repeats.sh); the files are more of
      the run's, its client output
  python -m tools.auto_repair.run_files regroup <config> <run directory>...
"""
import glob
import os
import re
import shutil
import sys

from tools.auto_repair import bench_config, paths

AGENT_LOG = "agent.log"   # the package's log: <package>.log while the run runs
STAGE_LOGS = ("build.log", "acceptance.log", "acceptance.status", "network.log")
ATTEMPT = re.compile(r"attempt(\d+)_messages\.json$")


def diff_log_dir() -> str:
    """Where server.py writes the diff logs (BENCH_DIFF_LOG_DIR)."""
    return os.path.join(bench_config.REPO, os.getenv("BENCH_DIFF_LOG_DIR") or os.path.join("data", "case_study"))


def cases(dirs: dict) -> list:
    """The cases of a direction (dirs: bench_config.run_paths)."""
    base = dirs["base_dir"]
    return sorted(d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))) if os.path.isdir(base) else []


def flat_name(package: str, name: str) -> str:
    """The name of a package's file while its run runs, and in runs archived
    before 2026-12-11."""
    return f"{package}.log" if name == AGENT_LOG else f"{package}_{name}"


def split_name(filename: str, packages) -> tuple:
    """(package, name in the package's directory) of a file named after one of
    packages, or None. Longest names first: meow_hash_status.json is
    meow_hash's, not meow's."""
    for package in sorted(packages, key=len, reverse=True):
        if filename == f"{package}.log":
            return package, AGENT_LOG
        if filename.startswith(package + "_"):
            return package, filename[len(package) + 1:]
    return None


def find(run_dir: str, package: str, name: str):
    """A package's file in a run's directory, in either layout (or at the top of
    the result or log directory while the run runs), or None."""
    for path in (os.path.join(run_dir, package, name), os.path.join(run_dir, flat_name(package, name))):
        if os.path.isfile(path):
            return path
    return None


def package_files(run_dir: str, name: str) -> list:
    """[(package, path)] of the packages of a run's directory that have the file
    `name` (result.json, status.json...), in either layout, by package."""
    found = {os.path.basename(os.path.dirname(p)): p
             for p in glob.glob(os.path.join(glob.escape(run_dir), "*", name))}
    for p in glob.glob(os.path.join(glob.escape(run_dir), "*_" + name)):
        found.setdefault(os.path.basename(p)[:-len("_" + name)], p)
    return sorted(found.items())


def attempt_files(run_dir: str, package: str) -> dict:
    """{n: path} of the conversations of a package's attempts in a run's directory."""
    files = {}
    for pattern in (os.path.join(glob.escape(package), "attempt*_messages.json"),
                    glob.escape(package) + "_attempt*_messages.json"):
        for path in glob.glob(os.path.join(glob.escape(run_dir), pattern)):
            files[int(ATTEMPT.search(path).group(1))] = path
    return dict(sorted(files.items()))


def attempt_packages(run_dir: str) -> list:
    """The packages with conversations in a run's directory."""
    run = glob.escape(run_dir)
    new = {os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(run, "*", "attempt*_messages.json"))}
    old = {re.sub(r"_attempt\d+_messages\.json$", "", os.path.basename(p))
           for p in glob.glob(os.path.join(run, "*_attempt*_messages.json"))}
    return sorted(new | old)


def place(path: str, run_dir: str, packages) -> str:
    """Move a file into a run's directory: into its package's directory if it is
    named after one of packages. Returns the package, or None."""
    owner = split_name(os.path.basename(path), packages)
    target = os.path.join(run_dir, *owner) if owner else os.path.join(run_dir, os.path.basename(path))
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.move(path, target)
    return owner[0] if owner else None


def archive(dirs: dict, packages, name: str, stage_root: str = None, logs=()) -> list:
    """Move the files of the run that ended (or was stopped) into its directory
    `name`: those at the top of the result and log directories (dirs:
    bench_config.run_paths), the packages' diff logs and `logs`, more files of
    the run. packages: the cases the files can be of. With stage_root, it also
    copies the logs of the last build of each package of the run, if the run
    made it. Returns the paths of the files moved."""
    config = os.path.join(dirs["log_dir"], "config.yaml")
    # run_repeats.sh copies the config there as the run starts: a stage log
    # written after it is this run's
    since = os.path.getmtime(config) if os.path.isfile(config) else None
    files = [(os.path.join(top, f), top) for top in (dirs["result_dir"], dirs["log_dir"]) if os.path.isdir(top)
             for f in sorted(os.listdir(top)) if os.path.isfile(os.path.join(top, f))]
    files += [(os.path.join(diff_log_dir(), f"{p}_diff.log"), dirs["log_dir"]) for p in packages]
    files += [(path, dirs["log_dir"]) for path in logs]
    moved, ran = [], set()
    for path, top in files:
        if os.path.isfile(path):
            ran.add(place(path, os.path.join(top, name), packages))
            moved.append(path)
    for package in sorted(ran - {None}) if stage_root and since is not None else []:
        for log in STAGE_LOGS:
            source = os.path.join(stage_root, package, "run", log)
            if os.path.isfile(source) and os.path.getmtime(source) >= since:
                target = os.path.join(dirs["log_dir"], name, package, log)
                os.makedirs(os.path.dirname(target), exist_ok=True)
                shutil.copy2(source, target)
    return moved


def regroup(run_dir: str, packages) -> list:
    """Move the packages' files at the top of a run's directory (a run archived
    before 2026-12-11) into a directory for each package. Returns the files moved."""
    moved = []
    for filename in sorted(os.listdir(run_dir)):
        path = os.path.join(run_dir, filename)
        if os.path.isfile(path) and split_name(filename, packages):
            place(path, run_dir, packages)
            moved.append(path)
    return moved


def main(argv: list) -> None:
    if len(argv) < 3 or argv[0] not in ("archive", "regroup"):
        sys.exit(__doc__)
    command, config = argv[0], argv[1]
    cfg = bench_config.load(config)
    dirs = bench_config.run_paths(cfg)
    if command == "archive":
        stage_root = paths.build_dirs(cfg.get("build") or {})["stage_root"]
        archive(dirs, cases(dirs), argv[2], stage_root, argv[3:])
    else:
        for run_dir in argv[2:]:
            print(f"{run_dir}: {len(regroup(run_dir, cases(dirs)))} files moved")


if __name__ == "__main__":
    main(sys.argv[1:])
