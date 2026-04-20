# AX: SCRIPT | SUM: parse args, collect replica findings, union by mode, score manifests, write outputs | SIG: v1
#!/usr/bin/env python3
"""Union findings across multiple replicas/configs and score the union.

Usage modes:

  # multi-run union of same config, N replicas
  union_score.py multi-run results/<run_id>/<fixture>/<config_id>/

  # multi-model union across configs on same fixture
  union_score.py multi-model results/<run_id>/<fixture>/ --configs codex_high__free_form,claude_sonnet__free_form

  # ensemble of everything in a fixture (ALL configs × ALL replicas)
  union_score.py ensemble results/<run_id>/<fixture>/
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from lib.score import score
from lib.union import union_findings


BENCH_ROOT = Path(__file__).parent


def _load_replica(replica_dir: Path) -> tuple[dict, list[dict]]:
    meta = json.loads((replica_dir / "metadata.json").read_text())
    findings_blob = yaml.safe_load((replica_dir / "findings.yaml").read_text())
    return meta, findings_blob.get("findings", [])


def _score_union(findings: list[dict], fixture: str, out_dir: Path, label: str, src_meta: list[dict]) -> dict:
    manifest = BENCH_ROOT / "fixtures" / fixture / "manifest.yaml"
    result = score(findings, manifest)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "union_findings.yaml").write_text(yaml.safe_dump({"findings": findings}, sort_keys=False))
    payload = {
        "label": label,
        "fixture": fixture,
        "num_sources": len(src_meta),
        "sources": [f"{m.get('model')}__{m.get('strategy')}/{m.get('replica')}" for m in src_meta],
        "total_tokens_out": sum(m.get("tokens_out") or 0 for m in src_meta) or None,
        "total_elapsed_seconds": round(sum(m.get("elapsed_seconds") or 0 for m in src_meta), 2),
        "union_size": len(findings),
        "recall": result.recall,
        "precision": result.precision,
        "severity_weighted_recall": result.severity_weighted_recall,
        "caught": result.caught,
        "missed": result.missed,
        "unmatched_findings": result.unmatched_findings,
    }
    (out_dir / "union_score.json").write_text(json.dumps(payload, indent=2))
    return payload


def multi_run(config_dir: Path) -> dict:
    fixture = config_dir.parent.name
    replica_dirs = sorted(d for d in config_dir.iterdir() if d.is_dir() and (d / "metadata.json").exists())
    sources = [_load_replica(d) for d in replica_dirs]
    all_findings = [s[1] for s in sources]
    metas = [s[0] for s in sources]
    unioned, _ = union_findings(all_findings)
    label = f"multi_run/{config_dir.name}"
    return _score_union(unioned, fixture, config_dir / "_union", label, metas)


def multi_model(fixture_dir: Path, configs: list[str]) -> dict:
    fixture = fixture_dir.name
    all_findings = []
    metas = []
    for cfg in configs:
        cfg_dir = fixture_dir / cfg
        if not cfg_dir.exists():
            print(f"[warn] missing config dir {cfg_dir}")
            continue
        for rd in sorted(d for d in cfg_dir.iterdir() if (d / "metadata.json").exists()):
            m, f = _load_replica(rd)
            all_findings.append(f)
            metas.append(m)
    unioned, _ = union_findings(all_findings)
    out_dir = fixture_dir / "_union_multi_model"
    label = f"multi_model/{'+'.join(configs)}"
    return _score_union(unioned, fixture, out_dir, label, metas)


def ensemble(fixture_dir: Path) -> dict:
    fixture = fixture_dir.name
    all_findings = []
    metas = []
    for cfg_dir in sorted(d for d in fixture_dir.iterdir() if d.is_dir() and not d.name.startswith("_")):
        for rd in sorted(d for d in cfg_dir.iterdir() if (d / "metadata.json").exists()):
            m, f = _load_replica(rd)
            all_findings.append(f)
            metas.append(m)
    unioned, _ = union_findings(all_findings)
    out_dir = fixture_dir / "_union_ensemble"
    return _score_union(unioned, fixture, out_dir, "ensemble_all", metas)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["multi-run", "multi-model", "ensemble"])
    ap.add_argument("target", type=Path)
    ap.add_argument("--configs", help="comma-separated config dirs (multi-model only)")
    args = ap.parse_args()
    if args.mode == "multi-run":
        payload = multi_run(args.target)
    elif args.mode == "multi-model":
        payload = multi_model(args.target, args.configs.split(","))
    else:
        payload = ensemble(args.target)
    print(json.dumps({k: v for k, v in payload.items() if k not in {"caught", "missed", "unmatched_findings"}}, indent=2))
    print(f"full → {args.target}/_union*/union_score.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
