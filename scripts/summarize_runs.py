"""Summarize archived benchmark runs.

Usage: python scripts/summarize_runs.py <result_dir> [run_prefix]
Reads <result_dir>/<run>/<package>/result.json (<package>_result.json in runs
archived before 2026-12-11) and prints one row per package and run,
followed by the success rate and mean cost of each run prefix.
"""
import glob
import json
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from tools.auto_repair import run_files  # noqa: E402

result_dir = sys.argv[1]
prefix = sys.argv[2] if len(sys.argv) > 2 else ""

rows = []
for run_dir in sorted(d for d in glob.glob(os.path.join(result_dir, f"{prefix}*")) if os.path.isdir(d)):
    for _, path in run_files.package_files(run_dir, "result.json"):
        with open(path) as f:
            rows.append((os.path.basename(run_dir), json.load(f)))

header = f"{'run':<28} {'package':<20} {'ok':<5} {'att':<4} {'by':<10} {'min':>6} {'calls':>6} {'cost $':>8}"
print(header)
print("-" * len(header))
groups = defaultdict(list)
for run, d in rows:
    ok_text = "yes" if d["success"] else "INFRA" if d.get("infrastructure_error") else "no"
    print(f"{run:<28} {d['package']:<20} {ok_text:<5} "
          f"{str(d.get('success_attempt') or '-'):<4} {str(d.get('success_verified_by') or '-'):<10} "
          f"{d['minutes']:>6} {d['llm_calls']:>6} {d['cost_usd']:>8.4f}")
    groups[run.rsplit("_", 1)[0]].append(d)

print()
for group, ds in groups.items():
    infra = [d for d in ds if d.get("infrastructure_error")]
    ds = [d for d in ds if not d.get("infrastructure_error")]   # not counted: not caused by the package
    ok = sum(d["success"] for d in ds)
    cost = sum(d["cost_usd"] for d in ds) / len(ds) if ds else 0.0
    extra = f" ({len(infra)} not counted: infrastructure error)" if infra else ""
    print(f"{group}: {ok}/{len(ds)} successful, mean cost ${cost:.4f}{extra}")
