# AX: SCRIPT | SUM: dedup replica findings, score similarity, cluster duplicates, emit unioned rows and dup map | SIG: v1
"""Union findings from multiple replicas/models into a deduplicated set.

Used by multi_run_consensus strategy (same model/strategy, N replicas, union)
and multi_model_consensus (different models, union).

Dedup logic: two findings are "same" if similarity >= 0.6 (same heuristic as
scorer minus the file-alone guardrail, because here we compare finding-to-finding).
"""
from __future__ import annotations

from typing import Iterable

from .score import _meaningful_tokens


def _finding_sim(a: dict, b: dict) -> float:
    s = 0.0
    if a.get("file") == b.get("file") and a.get("file"):
        s += 0.20
    a_lo, a_hi = a.get("line_range", [0, 0])
    b_lo, b_hi = b.get("line_range", [0, 0])
    if a_hi and b_hi:
        overlap = min(a_hi, b_hi) - max(a_lo, b_lo)
        if overlap >= 0:
            s += 0.25
        elif min(abs(a_lo - b_hi), abs(b_lo - a_hi)) <= 20:
            s += 0.10
    a_tok = _meaningful_tokens(" ".join([a.get("symptom", ""), a.get("invariant_violated", ""), a.get("evidence", "")]))
    b_tok = _meaningful_tokens(" ".join([b.get("symptom", ""), b.get("invariant_violated", ""), b.get("evidence", "")]))
    if a_tok and b_tok:
        inter = len(a_tok & b_tok)
        jacc = inter / len(a_tok | b_tok)
        if inter >= 3:
            s += 0.55 * min(1.0, jacc * 3)
    return min(1.0, s)


def union_findings(all_findings: list[list[dict]], dedup_threshold: float = 0.55) -> tuple[list[dict], list[dict]]:
    """Return (unioned, dup_map) where dup_map lists dropped duplicates with their cluster head."""
    # flat list of (source_idx, finding)
    flat: list[tuple[int, dict]] = []
    for src_idx, findings in enumerate(all_findings):
        for f in findings or []:
            flat.append((src_idx, f))

    # cluster
    clusters: list[list[tuple[int, dict]]] = []
    for entry in flat:
        placed = False
        for cluster in clusters:
            # compare to cluster head
            if _finding_sim(entry[1], cluster[0][1]) >= dedup_threshold:
                cluster.append(entry)
                placed = True
                break
        if not placed:
            clusters.append([entry])

    unioned = []
    dup_map = []
    for ci, cluster in enumerate(clusters):
        head = cluster[0][1]
        sources = sorted({e[0] for e in cluster})
        # upgrade severity to highest seen in cluster
        sev_order = {"S0": 3, "S1": 2, "S2": 1}
        best_sev = max((e[1].get("severity", "S2") for e in cluster), key=lambda s: sev_order.get(s, 0))
        union_entry = {
            **head,
            "severity": best_sev,
            "_cluster_id": ci,
            "_source_count": len(cluster),
            "_source_replicas": sources,
        }
        unioned.append(union_entry)
        if len(cluster) > 1:
            for _, f in cluster[1:]:
                dup_map.append({
                    "cluster_id": ci,
                    "head_symptom": head.get("symptom", "")[:120],
                    "dup_symptom": f.get("symptom", "")[:120],
                })
    return unioned, dup_map
