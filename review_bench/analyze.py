# AX: SCRIPT | SUM: load run replicas, score findings, aggregate unions by cfg/model/strat, emit rows+report | SIG: v1
#!/usr/bin/env python3
"""Generate comparison report from a matrix run.

Consumes results/<run_id>/ and produces:
  - report.md      ranked comparison table answering "which combo gets all the bugs"
  - ensemble.json  union-of-all-runs per fixture (upper bound recall)
  - per_model.json per-model aggregate (across strategies)
  - per_strategy.json per-strategy aggregate (across models)

Usage:
  analyze.py results/<run_id>/
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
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


def _score_union(findings: list[dict], fixture: str) -> dict:
    manifest = BENCH_ROOT / "fixtures" / fixture / "manifest.yaml"
    r = score(findings, manifest)
    return {
        "recall": r.recall,
        "precision": r.precision,
        "sev_weighted_recall": r.severity_weighted_recall,
        "caught": len(r.caught),
        "missed": [m["bug_id"] for m in r.missed],
        "unmatched_count": len(r.unmatched_findings),
    }


def analyze(run_dir: Path) -> None:
    # gather: rows per (fixture, config, replica)
    rows: list[dict] = []
    per_fixture_findings: dict[str, list[list[dict]]] = defaultdict(list)
    per_fixture_config_findings: dict[tuple, list[list[dict]]] = defaultdict(list)
    per_fixture_model_findings: dict[tuple, list[list[dict]]] = defaultdict(list)
    per_fixture_strategy_findings: dict[tuple, list[list[dict]]] = defaultdict(list)

    for fixture_dir in sorted(d for d in run_dir.iterdir() if d.is_dir()):
        fixture = fixture_dir.name
        for cfg_dir in sorted(d for d in fixture_dir.iterdir() if d.is_dir() and not d.name.startswith("_")):
            config_id = cfg_dir.name
            model, _, strategy = config_id.partition("__")
            for rd in sorted(d for d in cfg_dir.iterdir() if (d / "metadata.json").exists()):
                meta, findings = _load_replica(rd)
                manifest = BENCH_ROOT / "fixtures" / fixture / "manifest.yaml"
                res = score(findings, manifest)
                rows.append({
                    "fixture": fixture,
                    "config_id": config_id,
                    "model": model,
                    "strategy": strategy,
                    "replica": meta.get("replica", "r1"),
                    "recall": res.recall,
                    "precision": res.precision,
                    "sev_weighted_recall": res.severity_weighted_recall,
                    "findings_count": meta.get("findings_count"),
                    "elapsed_seconds": meta.get("elapsed_seconds"),
                    "tokens_out": meta.get("tokens_out"),
                    "parse_error": meta.get("parse_error"),
                    "caught_ids": [c["bug_id"] for c in res.caught],
                    "missed_ids": [m["bug_id"] for m in res.missed],
                    "unmatched_count": len(res.unmatched_findings),
                })
                per_fixture_findings[fixture].append(findings)
                per_fixture_config_findings[(fixture, config_id)].append(findings)
                per_fixture_model_findings[(fixture, model)].append(findings)
                per_fixture_strategy_findings[(fixture, strategy)].append(findings)

    # per-config union (multi-run within same config)
    union_rows = []
    for (fixture, config_id), findings_list in per_fixture_config_findings.items():
        if len(findings_list) < 2:
            continue
        unioned, _ = union_findings(findings_list)
        sc = _score_union(unioned, fixture)
        union_rows.append({
            "kind": "multi_run",
            "fixture": fixture,
            "config_id": config_id,
            "replicas": len(findings_list),
            **sc,
            "union_size": len(unioned),
        })

    # per-model union (model across strategies)
    for (fixture, model), findings_list in per_fixture_model_findings.items():
        unioned, _ = union_findings(findings_list)
        sc = _score_union(unioned, fixture)
        union_rows.append({
            "kind": "same_model_all_strategies",
            "fixture": fixture,
            "config_id": f"{model}__ALL_STRATS",
            "replicas": len(findings_list),
            **sc,
            "union_size": len(unioned),
        })

    # per-strategy union (strategy across models)
    for (fixture, strategy), findings_list in per_fixture_strategy_findings.items():
        unioned, _ = union_findings(findings_list)
        sc = _score_union(unioned, fixture)
        union_rows.append({
            "kind": "same_strategy_all_models",
            "fixture": fixture,
            "config_id": f"ALL_MODELS__{strategy}",
            "replicas": len(findings_list),
            **sc,
            "union_size": len(unioned),
        })

    # full ensemble (everything)
    for fixture, findings_list in per_fixture_findings.items():
        unioned, _ = union_findings(findings_list)
        sc = _score_union(unioned, fixture)
        union_rows.append({
            "kind": "ensemble",
            "fixture": fixture,
            "config_id": "ENSEMBLE_ALL",
            "replicas": len(findings_list),
            **sc,
            "union_size": len(unioned),
        })

    # emit
    (run_dir / "rows.json").write_text(json.dumps(rows, indent=2))
    (run_dir / "union_rows.json").write_text(json.dumps(union_rows, indent=2))
    _emit_report(run_dir, rows, union_rows)


def _emit_report(run_dir: Path, rows: list[dict], union_rows: list[dict]) -> None:
    out = [f"# Review Bench — matrix report `{run_dir.name}`", ""]

    out.append("## Single-shot results (per replica)")
    out.append("")
    out.append("Ranked by recall, then by cost-efficiency (recall / tokens_out).")
    out.append("")
    out.append("| rank | fixture | model | strategy | replica | recall | sev-rec | prec | findings | tokens | secs | parse |")
    out.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    sortable = sorted(rows, key=lambda r: (-r["recall"], -r["sev_weighted_recall"], r["tokens_out"] or 1e9))
    for i, r in enumerate(sortable, 1):
        out.append(
            f"| {i} | {r['fixture']} | {r['model']} | {r['strategy']} | {r['replica']} "
            f"| {r['recall']:.2f} | {r['sev_weighted_recall']:.2f} | {r['precision']:.2f} "
            f"| {r['findings_count']} | {r['tokens_out'] or '?'} | {r['elapsed_seconds'] or '?'} "
            f"| {'ERR' if r['parse_error'] else 'ok'} |"
        )

    out.append("")
    out.append("## Union strategies (does combining findings get us to 100%?)")
    out.append("")
    out.append("| kind | config | fixture | replicas | union_size | recall | sev-rec | missed-bugs |")
    out.append("|---|---|---|---|---|---|---|---|")
    for u in sorted(union_rows, key=lambda r: (r["fixture"], -r["recall"])):
        missed_str = ",".join(u["missed"]) if u["missed"] else "—"
        out.append(
            f"| {u['kind']} | `{u['config_id']}` | {u['fixture']} | {u['replicas']} "
            f"| {u['union_size']} | {u['recall']:.2f} | {u['sev_weighted_recall']:.2f} | {missed_str} |"
        )

    out.append("")
    out.append("## Bug-level detection rate (which bugs are hardest?)")
    out.append("")
    from collections import Counter
    bug_hits: Counter = Counter()
    bug_total = 0
    for r in rows:
        for bid in r["caught_ids"]:
            bug_hits[bid] += 1
        bug_total += 1
    if bug_total and bug_hits:
        out.append(f"Across {bug_total} single-shot runs, detection rate per bug:")
        out.append("")
        out.append("| bug_id | caught_in_N_runs | detection_rate |")
        out.append("|---|---|---|")
        all_bug_ids = set()
        for r in rows:
            for m in r["missed_ids"]:
                all_bug_ids.add(m)
            for c in r["caught_ids"]:
                all_bug_ids.add(c)
        for bid in sorted(all_bug_ids):
            hits = bug_hits.get(bid, 0)
            out.append(f"| {bid} | {hits}/{bug_total} | {hits / bug_total:.2f} |")

    out.append("")
    out.append("## Model × Strategy heatmap (best recall across replicas)")
    out.append("")
    models = sorted({r["model"] for r in rows})
    strategies = sorted({r["strategy"] for r in rows})
    heat: dict = {(m, s): [] for m in models for s in strategies}
    for r in rows:
        heat[(r["model"], r["strategy"])].append(r["recall"])
    header = "| model \\ strategy | " + " | ".join(strategies) + " |"
    sep = "|---|" + "---|" * len(strategies)
    out.append(header)
    out.append(sep)
    for m in models:
        cells = []
        for s in strategies:
            vals = heat[(m, s)]
            if not vals:
                cells.append("—")
            else:
                cells.append(f"{max(vals):.2f} (best of {len(vals)})")
        out.append(f"| {m} | " + " | ".join(cells) + " |")

    out.append("")
    out.append("## Model aggregate (avg recall across all strategies × replicas)")
    out.append("")
    out.append("| model | runs | avg_recall | avg_sev_recall | avg_precision | avg_tokens_out | avg_secs |")
    out.append("|---|---|---|---|---|---|---|")
    for m in models:
        mrows = [r for r in rows if r["model"] == m]
        if not mrows:
            continue
        n = len(mrows)
        avg_r = sum(r["recall"] for r in mrows) / n
        avg_sr = sum(r["sev_weighted_recall"] for r in mrows) / n
        avg_p = sum(r["precision"] for r in mrows) / n
        tokens = [r["tokens_out"] for r in mrows if r["tokens_out"]]
        secs = [r["elapsed_seconds"] for r in mrows if r["elapsed_seconds"]]
        avg_t = int(sum(tokens) / len(tokens)) if tokens else "?"
        avg_s = int(sum(secs) / len(secs)) if secs else "?"
        out.append(f"| {m} | {n} | {avg_r:.2f} | {avg_sr:.2f} | {avg_p:.2f} | {avg_t} | {avg_s} |")

    out.append("")
    out.append("## Strategy aggregate (avg recall across all models × replicas)")
    out.append("")
    out.append("| strategy | runs | avg_recall | avg_sev_recall | avg_precision |")
    out.append("|---|---|---|---|---|")
    for s in strategies:
        srows = [r for r in rows if r["strategy"] == s]
        if not srows:
            continue
        n = len(srows)
        avg_r = sum(r["recall"] for r in srows) / n
        avg_sr = sum(r["sev_weighted_recall"] for r in srows) / n
        avg_p = sum(r["precision"] for r in srows) / n
        out.append(f"| {s} | {n} | {avg_r:.2f} | {avg_sr:.2f} | {avg_p:.2f} |")

    out.append("")
    out.append("## Recommendations")
    out.append("")
    # best single combo
    best_single = max(rows, key=lambda r: (r["recall"], r["sev_weighted_recall"]))
    out.append(f"- **Best single-shot**: `{best_single['model']}` + `{best_single['strategy']}` → recall {best_single['recall']:.2f}, "
               f"{best_single['findings_count']} findings, {best_single['tokens_out'] or '?'} tokens.")
    # best union
    if union_rows:
        best_union = max(union_rows, key=lambda u: (u["recall"], u["sev_weighted_recall"], -u["union_size"]))
        out.append(f"- **Best union**: `{best_union['kind']}` / `{best_union['config_id']}` → recall {best_union['recall']:.2f}, "
                   f"union_size {best_union['union_size']}, {best_union['replicas']} sources.")
    # bugs nobody found
    never_caught = [bid for bid in sorted(all_bug_ids) if bug_hits.get(bid, 0) == 0] if 'all_bug_ids' in locals() else []
    if never_caught:
        out.append(f"- **Bugs no single-shot reviewer caught**: {', '.join(never_caught)}. "
                   "These are the true depth-first blind spots.")

    (run_dir / "report.md").write_text("\n".join(out) + "\n")
    print("\n".join(out[:80]))
    print(f"\n[full report] {run_dir / 'report.md'}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", type=Path)
    args = ap.parse_args()
    analyze(args.run_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
