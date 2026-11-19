#!/bin/bash
# Build recipe for hatch, as it builds on x86_64: hatch and its build backend
# (backend/, hatchling) installed in a virtual environment with their
# dependencies and the tools of its test environment (hatch.toml, hatch-test),
# which pip fetches as on x86_64. It runs from the case directory in the
# environment envs/py-power9, with $BENCH_CACHE_DIR (this run's build state),
# $BENCH_SHARED_CACHE_DIR (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd hatch
# a release archive has no git history for hatch-vcs to read the version from
export SETUPTOOLS_SCM_PRETEND_VERSION=1.18.0
export PIP_CACHE_DIR=$BENCH_SHARED_CACHE_DIR/pip
venv=$BENCH_CACHE_DIR/venv
[ -x "$venv/bin/python" ] || "${PYTHON:-python3}" -m venv "$venv"
"$venv/bin/pip" install ./backend . pytest pytest-xdist pytest-mock pyfakefs \
  filelock flit-core trustme editables
# this build of hatch and hatchling over an earlier one
"$venv/bin/pip" install --no-deps --force-reinstall ./backend .
"$venv/bin/hatch" --version
