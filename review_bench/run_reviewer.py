# AX: SCRIPT | SUM: load fixtures, build prompt, call adapter, persist outputs, extract findings, write meta | SIG: v1
#!/usr/bin/env python3
"""Run one (fixture × strategy × model) reviewer pass.

Usage:
  run_reviewer.py --fixture pkt_async_51d20e0 --strategy free_form --model codex_high

Outputs: results/<run_id>/<config_id>/<replica>/
    prompt.txt
    raw_stdout.txt
    raw_stderr.txt
    findings.yaml   (normalized)
    metadata.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from lib import adapters, normalize, prompts


BENCH_ROOT = Path(__file__).parent


def load_fixture(fixture_id: str) -> dict[str, str]:
    fdir = BENCH_ROOT / "fixtures" / fixture_id
    if not fdir.exists():
        raise FileNotFoundError(f"no fixture at {fdir}")
    files = {}
    for py in sorted(fdir.glob("*.py")):
        files[py.name] = py.read_text()
    return files


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", required=True)
    ap.add_argument("--strategy", required=True, choices=list(prompts.STRATEGIES.keys()))
    ap.add_argument("--model", required=True, choices=list(adapters.ADAPTERS.keys()))
    ap.add_argument("--run-id", default=time.strftime("%Y-%m-%d_%H%M%S"))
    ap.add_argument("--replica", default="r1")
    ap.add_argument("--dry-run", action="store_true", help="emit prompt only, skip model call")
    args = ap.parse_args()

    files = load_fixture(args.fixture)
    prompt = prompts.build_prompt(args.strategy, files)

    config_id = f"{args.model}__{args.strategy}"
    out_dir = BENCH_ROOT / "results" / args.run_id / args.fixture / config_id / args.replica
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "prompt.txt").write_text(prompt)

    if args.dry_run:
        print(f"[dry-run] prompt written to {out_dir / 'prompt.txt'}")
        return 0

    adapter = adapters.ADAPTERS[args.model]
    print(f"[run] {config_id} on {args.fixture} ({args.replica}) — prompt {len(prompt)} bytes")
    try:
        result = adapter(prompt)
    except Exception as exc:  # noqa: BLE001
        (out_dir / "error.txt").write_text(f"{type(exc).__name__}: {exc}")
        print(f"[fail] {config_id}: {exc}")
        return 2

    (out_dir / "raw_stdout.txt").write_text(result.raw_stdout)
    (out_dir / "raw_stderr.txt").write_text(result.raw_stderr)

    findings_blob = normalize.extract_findings(result.raw_stdout)
    (out_dir / "findings.yaml").write_text(yaml.safe_dump(findings_blob, sort_keys=False))

    meta = {
        "fixture": args.fixture,
        "strategy": args.strategy,
        "model": args.model,
        "provider": result.provider,
        "model_id": result.model,
        "elapsed_seconds": round(result.elapsed_seconds, 2),
        "exit_code": result.exit_code,
        "tokens_in": result.tokens_in,
        "tokens_out": result.tokens_out,
        "cost_estimate_usd": result.cost_estimate_usd,
        "findings_count": len(findings_blob["findings"]),
        "parse_error": findings_blob.get("raw_parse_error"),
        "run_id": args.run_id,
        "replica": args.replica,
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2))
    print(f"[ok] {config_id}: {meta['findings_count']} findings in {meta['elapsed_seconds']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
