# AX: SCRIPT | SUM: parse plan yaml, build grid, run run_reviewer jobs, score results, return fail count | SIG: v1
#!/usr/bin/env python3
"""Orchestrator — run a matrix of (fixture × strategy × model × replica).

Configs are YAML lists; keep it simple. Example:

    fixtures: [dlq_urgency_067ec69, librarian_ce7e89d]
    strategies: [free_form, forced_enumeration]
    models: [codex_high, gemini_flash]
    replicas: 2

Serial execution by default; --parallel N for concurrent replicas (careful with
quotas).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import subprocess
import sys
import time
from pathlib import Path

import yaml


BENCH_ROOT = Path(__file__).parent


def run_one(fixture: str, strategy: str, model: str, replica: str, run_id: str, dry_run: bool = False) -> int:
    cmd = [
        sys.executable,
        str(BENCH_ROOT / "run_reviewer.py"),
        "--fixture", fixture,
        "--strategy", strategy,
        "--model", model,
        "--run-id", run_id,
        "--replica", replica,
    ]
    if dry_run:
        cmd.append("--dry-run")
    print(f"[bench] {fixture} | {model} | {strategy} | {replica}")
    return subprocess.call(cmd)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", type=Path, required=True, help="YAML with fixtures/strategies/models/replicas")
    ap.add_argument("--run-id", default=time.strftime("%Y-%m-%d_%H%M%S"))
    ap.add_argument("--parallel", type=int, default=1)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    plan = yaml.safe_load(args.plan.read_text())
    fixtures = plan["fixtures"]
    strategies = plan["strategies"]
    models = plan["models"]
    replicas = plan.get("replicas", 1)

    jobs = []
    for fx in fixtures:
        for st in strategies:
            for md in models:
                for r in range(1, int(replicas) + 1):
                    jobs.append((fx, st, md, f"r{r}"))
    print(f"[bench] plan={args.plan.name} run_id={args.run_id} jobs={len(jobs)} parallel={args.parallel}")

    fails = 0
    if args.parallel <= 1:
        for j in jobs:
            rc = run_one(*j, args.run_id, args.dry_run)
            fails += 1 if rc != 0 else 0
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.parallel) as ex:
            futures = [ex.submit(run_one, *j, args.run_id, args.dry_run) for j in jobs]
            for f in concurrent.futures.as_completed(futures):
                fails += 1 if f.result() != 0 else 0

    subprocess.call([sys.executable, str(BENCH_ROOT / "score.py"), str(BENCH_ROOT / "results" / args.run_id)])
    print(f"[bench] done — fails={fails}/{len(jobs)}")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
