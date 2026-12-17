#!/bin/bash
# Validate build-recipe cases on x86_64, the source architecture: each case
# must build there as it is and pass its acceptance test, or a failure on
# ppc64le may come from the case (its recipe or its environment) and not from
# the architecture. A baseline that fails early on ppc64le (dolphin's platform
# check) hides whatever would fail after it.
#
# Run it on an x86_64 host with conda (Miniforge) and docker. It works in a
# copy of the repository under WORKDIR with its own BENCH_HOME and stage: the
# environments are solved for x86_64 there, so the ppc64le locks of envs/ are
# never touched. The cases and their acceptance tests are copied from this
# checkout as they are (sources and uncommitted changes included); the
# framework's code comes from origin.
#
# Usage: dataset/validate_on_x86.sh WORKDIR CASE...
#   JOBS=<n> build jobs (default 6), CONDA=<path to conda> if not on PATH
# Results: WORKDIR/results.txt (one line per case) and WORKDIR/logs/.
set -euo pipefail
[ $# -ge 2 ] || { echo "usage: $0 WORKDIR CASE..."; exit 2; }
[ "$(uname -m)" = x86_64 ] || { echo "error: run this on an x86_64 host"; exit 2; }
CONDA=${CONDA:-$(command -v conda || command -v mamba || echo "$HOME/miniforge3/bin/conda")}
[ -x "$CONDA" ] || { echo "error: conda not found: install Miniforge or set CONDA=/path/to/conda"; exit 2; }
docker info >/dev/null 2>&1 || { echo "error: docker is not usable by $(id -un)"; exit 2; }
export CONDA

here=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$1"
work=$(cd "$1" && pwd)
shift
repo=$work/repo
mkdir -p "$work/logs"
export BENCH_HOME=$work/home BENCH_STAGE_ROOT=$work/stage

if [ -d "$repo/.git" ]; then
  # what the last validation copied there (cases, tests, bench.yaml) goes; this run copies its own
  git -C "$repo" reset -q --hard
  git -C "$repo" pull -q --ff-only
else
  git clone -q "$(git -C "$here" remote get-url origin)" "$repo"
fi
if [ ! -x "$work/venv/bin/python" ]; then
  python3 -m venv "$work/venv"
  "$work/venv/bin/pip" install -q pyyaml python-dotenv
fi
py=$work/venv/bin/python
cd "$repo"
# the build jobs: the framework's default (5 GB of free memory per job) gives
# few on a workstation
"$py" - "${JOBS:-6}" <<'EOF'
import sys, yaml
with open("bench.yaml") as f:
    c = yaml.safe_load(f)
c.setdefault("build", {}).setdefault("script", {})["jobs"] = int(sys.argv[1])
with open("bench.yaml", "w") as f:
    yaml.safe_dump(c, f, sort_keys=False)
EOF

envs=()
for c in "$@"; do
  [ -d "$here/data/x86_64_to_ppc64le/$c" ] || { echo "error: no case $c"; exit 2; }
  rsync -a --delete "$here/data/x86_64_to_ppc64le/$c/" "data/x86_64_to_ppc64le/$c/"
  cp "$here/acceptance/x86_64_to_ppc64le/$c.sh" acceptance/x86_64_to_ppc64le/
  for f in "$here/acceptance/x86_64_to_ppc64le/${c}_"*; do   # files its test runs (e.g. <case>_tunnel.py)
    [ -e "$f" ] && cp "$f" acceptance/x86_64_to_ppc64le/
  done
  for f in prepare.sh assets.lock; do   # what its test fetches once (tools/auto_repair/test_assets.py)
    if [ -f "$here/acceptance/x86_64_to_ppc64le/$c.$f" ]; then
      cp "$here/acceptance/x86_64_to_ppc64le/$c.$f" acceptance/x86_64_to_ppc64le/
    else
      rm -f "acceptance/x86_64_to_ppc64le/$c.$f"
    fi
  done
  envs+=("$("$py" -c 'import json, sys; print(json.load(open(sys.argv[1]))["environment"])' \
    "data/x86_64_to_ppc64le/$c/manifest.json")")
done

for e in $(printf '%s\n' "${envs[@]}" | sort -u); do
  [ -f "$BENCH_HOME/envs/$e/.complete" ] && continue
  cp "$here/envs/$e/env.yaml" "envs/$e/env.yaml"
  rm -f "envs/$e/build.lock" "envs/$e/tools.lock"   # ppc64le packages
  # the glibc of the build container (RHEL 8: 2.28), as the ppc64le locks have
  # it (sysroot_linux-ppc64le 2.28): with a newer sysroot the compilers make
  # programs the container cannot run (build scripts, tests); and each package
  # env.yaml names without a version at the version of the ppc64le lock, so
  # that a release newer than the lock's (ffmpeg 9.1 for 9.0.2) does not fail
  # the case on x86_64 for what ppc64le never sees
  "$py" - "envs/$e/env.yaml" "$here/envs/$e/build.lock" <<'EOF'
import os, re, sys, yaml
with open(sys.argv[1]) as f:
    c = yaml.safe_load(f)
locked = {}
if os.path.isfile(sys.argv[2]):
    for line in open(sys.argv[2]):
        m = re.match(r"https://\S+/(?:linux-ppc64le|noarch)/(.+)-([^-]+)-([^-]+)\.(?:conda|tar\.bz2)#", line)
        if m:
            locked[m.group(1)] = m.group(2)
if c.get("conda"):
    c["conda"] = [f"{p}={locked[p]}" if isinstance(p, str) and p in locked else p for p in c["conda"]]
    if not any(str(p).startswith("sysroot_linux-64") for p in c["conda"]):
        c["conda"].append("sysroot_linux-64=2.28")
with open(sys.argv[1], "w") as f:
    yaml.safe_dump(c, f, sort_keys=False)
EOF
  echo "setting up $e (logs/env-$e.log)"
  make -s setup-env ENV="$e" PY="$py" > "$work/logs/env-$e.log" 2>&1 ||
    echo "  $e: setup failed, see logs/env-$e.log"
done

echo "# $(date '+%F %H:%M') $*" >> "$work/results.txt"
for c in "$@"; do
  e=$("$py" -c 'import json, sys; print(json.load(open(sys.argv[1]))["environment"])' \
    "data/x86_64_to_ppc64le/$c/manifest.json")
  if [ ! -f "$BENCH_HOME/envs/$e/.complete" ]; then
    printf '%-18s %-10s %s\n' "$c" ENV "environment $e not set up" | tee -a "$work/results.txt"
    continue
  fi
  if [ -f "acceptance/x86_64_to_ppc64le/$c.prepare.sh" ]; then
    # its test's assets, not compared with the lock: the target's may be other builds of the same
    if ! "$py" scripts/bench.py --config bench.yaml prepare-test "$c" --no-lock > "$work/logs/$c.prepare.log" 2>&1; then
      printf '%-18s %-10s %s\n' "$c" PREPARE "its prepare script failed (logs/$c.prepare.log)" | tee -a "$work/results.txt"
      continue
    fi
  fi
  echo "building $c (logs/$c.log)"
  start=$(date +%s)
  BENCH_CONFIG=$repo/bench.yaml "$py" dataset/recipe_baseline.py "data/x86_64_to_ppc64le/$c" \
    > "$work/logs/$c.log" 2>&1 || true
  minutes=$(( ($(date +%s) - start + 30) / 60 ))
  if grep -q "^Build succeeded" "$work/logs/$c.log"; then
    verdict=PASS
  elif grep -q "acceptance test failed" "$work/logs/$c.log"; then
    verdict=TEST-FAIL
  elif grep -q "^Build failed" "$work/logs/$c.log"; then
    verdict=BUILD-FAIL
  else
    verdict=ERROR
  fi
  # recipe_baseline.py saves a failure as the copy's log_failed.txt
  [ "$verdict" = PASS ] || cp "data/x86_64_to_ppc64le/$c/log_failed.txt" "$work/logs/$c.failed.txt" 2>/dev/null || true
  printf '%-18s %-10s %s min\n' "$c" "$verdict" "$minutes" | tee -a "$work/results.txt"
done
