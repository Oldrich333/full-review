# AX: SCRIPT | SUM: score replica findings against manifest, write score.json, scan run replicas, emit report | SIG: v1
#!/usr/bin/env python3
"""Score one replica directory against its fixture manifest.

Usage:
  score.py results/<run_id>/<fixture>/<config_id>/<replica>/
  score.py results/<run_id>/  # score entire run, emit summary.json + report.md
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from lib.score import score as score_one


BENCH_ROOT = Path(__file__).parent


def score_replica(replica_dir: Path) -> dict:
    meta = json.loads((replica_dir / "metadata.json").read_text())
    findings_blob = yaml.safe_load((replica_dir / "findings.yaml").read_text())
    fixture = meta["fixture"]
    manifest = BENCH_ROOT / "fixtures" / fixture / "manifest.yaml"
    result = score_one(findings_blob.get("findings", []), manifest)
    payload = {
        "config_id": f"{meta['model']}__{meta['strategy']}",
        "fixture": fixture,
        "replica": meta.get("replica", "r1"),
        "recall": result.recall,
        "precision": result.precision,
        "severity_weighted_recall": result.severity_weighted_recall,
        "caught": result.caught,
        "missed": result.missed,
        "unmatched_findings": result.unmatched_findings,
        "elapsed_seconds": meta.get("elapsed_seconds"),
        "tokens_out": meta.get("tokens_out"),
        "findings_count": meta.get("findings_count"),
        "parse_error": meta.get("parse_error"),
    }
    (replica_dir / "score.json").write_text(json.dumps(payload, indent=2))
    return payload


def score_run(run_dir: Path) -> list[dict]:
    scored = []
    for meta_path in sorted(run_dir.glob("*/*/*/metadata.json")):
        scored.append(score_replica(meta_path.parent))
    (run_dir / "summary.json").write_text(json.dumps(scored, indent=2))
    _emit_report(run_dir, scored)
    return scored


def _emit_report(run_dir: Path, scored: list[dict]) -> None:
    lines = ["# Review Bench — Run Report", f"Run: `{run_dir.name}`", "",
             "| config | fixture | replica | recall | sev-recall | precision | findings | tokens-out | secs | parse |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for s in scored:
        lines.append("| {config_id} | {fixture} | {replica} | {recall} | {sw} | {prec} | {fc} | {tok} | {secs} | {parse} |".format(
            config_id=s["config_id"],
            fixture=s["fixture"],
            replica=s["replica"],
            recall=s["recall"],
            sw=s["severity_weighted_recall"],
            prec=s["precision"],
            fc=s["findings_count"],
            tok=s["tokens_out"] or "?",
            secs=s["elapsed_seconds"] or "?",
            parse="err" if s.get("parse_error") else "ok",
        ))
    (run_dir / "report.md").write_text("\n".join(lines) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("target", type=Path)
    args = ap.parse_args()
    if (args.target / "metadata.json").exists():
        payload = score_replica(args.target)
        print(json.dumps(payload, indent=2))
    else:
        scored = score_run(args.target)
        print(f"[ok] scored {len(scored)} replicas → {args.target / 'report.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
