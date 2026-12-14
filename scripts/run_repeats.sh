#!/bin/bash
# Run the benchmark N times and archive every run in its own directory.
# Usage: scripts/run_repeats.sh <label> <n> [config]
#   label   name prefix of the run directories (runs are <label>_1 ... <label>_n)
#   n       number of runs
#   config  benchmark config (default: bench.yaml); each run keeps a copy with its logs
# The environment (OPENROUTER_PROVIDER, LLM_TEMPERATURE, LLM_MODEL, ...) is passed
# to client.py unchanged. PY chooses the Python interpreter (default: python3).
# In a run's directory every package has a directory of its own, which also
# keeps the logs of the package's last build in the run (the stage holds only
# those, and the package's next build overwrites them): see
# tools/auto_repair/run_files.py.
set -euo pipefail
cd "$(dirname "$0")/.."

label=${1:?label}
n=${2:?number of runs}
config=${3:-bench.yaml}
PY=${PY:-python3}

read -r result_dir log_dir < <("$PY" - "$config" <<'EOF'
import sys
from tools.auto_repair import bench_config
run = bench_config.run_paths(bench_config.load(sys.argv[1]))
print(run["result_dir"], run["log_dir"])
EOF
)

for i in $(seq 1 "$n"); do
  run="${label}_${i}"
  echo "=== $run ($(date '+%F %T'))"
  mkdir -p logs "$result_dir" "$log_dir"
  # the copy's time is the run's start: the stage logs written after it are the run's
  cp "$config" "$log_dir/config.yaml"
  BENCH_CONFIG=$config "$PY" client.py > "logs/pilot_${run}.log" 2>&1 || echo "client.py exited with an error, see logs/pilot_${run}.log"
  "$PY" -m tools.auto_repair.run_files archive "$config" "$run" "logs/pilot_${run}.log"
done

"$PY" scripts/summarize_runs.py "$result_dir" "$label"
