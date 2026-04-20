# AX: SCRIPT | SUM: match findings, score file/fn/line tokens, greedy pairing, emit status buckets | SIG: v1
"""Score reviewer findings against a ground-truth manifest.

MVP scoring — rubric-based semantic match (aliases + file + proximity);
LLM-judge for disputed cases is deferred to a later pass.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class MatchResult:
    recall: float
    precision: float
    severity_weighted_recall: float
    caught: list[dict] = field(default_factory=list)
    missed: list[dict] = field(default_factory=list)
    unmatched_findings: list[dict] = field(default_factory=list)
    per_bug_status: dict[str, str] = field(default_factory=dict)


_SEV_WEIGHT = {"S0": 3.0, "S1": 2.0, "S2": 1.0}


def _safe_line_range(val) -> tuple[int, int]:
    """Tolerate missing, wrong-length, or non-numeric line_range values.
    Returns (0, 0) when range cannot be determined — downstream treats this
    as 'no line info' and relies on file + content match."""
    if isinstance(val, list) and val:
        try:
            return int(val[0]), int(val[-1])
        except (TypeError, ValueError):
            return 0, 0
    if isinstance(val, int):
        return val, val
    return 0, 0


def _token_set(s: str) -> set[str]:
    return {w for w in s.lower().replace("/", " ").replace("_", " ").split() if len(w) >= 3}


_STOPWORDS = {
    "file", "line", "the", "and", "for", "with", "this", "that", "must",
    "not", "all", "any", "from", "when", "but", "are", "was", "its",
    "use", "using", "via", "has", "have", "been", "will", "can",
    "one", "two", "should", "would", "could", "per", "into", "out",
    "only", "also", "may", "more", "less", "both", "non",
}


def _meaningful_tokens(s: str) -> set[str]:
    raw = _token_set(s)
    return raw - _STOPWORDS


def _similarity(finding: dict, bug: dict) -> float:
    """Heuristic similarity 0..1 between a finding and a ground-truth bug.

    Components:
      file match          : 0.15
      function name hit   : 0.15 (manifest 'function' appears in finding text)
      line overlap/close  : 0.20 (overlap) / 0.08 (within 30 lines)
      content token score : 0.50 (Jaccard over meaningful tokens vs symptom+invariant+aliases)

    Guardrails:
      file-match alone (no content, no line, no function) cannot exceed 0.40.
      requires at least 2 meaningful tokens shared OR function name match for any content credit.
    """
    score = 0.0
    f_file = (finding.get("file") or "").strip()
    b_file = (bug.get("file") or "").strip()
    file_hit = bool(f_file and b_file and (
        f_file == b_file or f_file.endswith("/" + b_file) or b_file.endswith("/" + f_file)
    ))
    if file_hit:
        score += 0.15

    # function name signal
    bug_function = (bug.get("function") or "").strip()
    finding_text = " ".join([
        finding.get("symptom", ""),
        finding.get("invariant_violated", ""),
        finding.get("evidence", ""),
        finding.get("patch_intent", ""),
    ])
    func_hit = False
    if bug_function:
        # split by "/" and by whitespace; any distinctive token >=6 chars counts
        tokens = set()
        for alt in bug_function.replace(" / ", "/").split("/"):
            tokens.add(alt.strip())
            for t in alt.split():
                if len(t) >= 6:
                    tokens.add(t.strip())
        for t in tokens:
            if t and t in finding_text:
                score += 0.15
                func_hit = True
                break

    f_lo, f_hi = _safe_line_range(finding.get("line_range"))
    b_lo, b_hi = _safe_line_range(bug.get("line_range"))
    line_hit = 0.0
    if f_hi and b_hi:
        overlap = min(f_hi, b_hi) - max(f_lo, b_lo)
        if overlap >= 0:
            line_hit = 0.20
        elif min(abs(f_lo - b_hi), abs(b_lo - f_hi)) <= 30:
            line_hit = 0.08
    score += line_hit

    finding_tokens = _meaningful_tokens(finding_text)
    alias_bag = " ".join(
        [bug.get("symptom", ""), bug.get("invariant_violated", "")] + (bug.get("aliases") or [])
    )
    alias_tokens = _meaningful_tokens(alias_bag)

    content_score = 0.0
    if alias_tokens and finding_tokens:
        inter = len(finding_tokens & alias_tokens)
        # geometric-mean-style recall: how much of bug's meaningful vocab is in finding
        recall = inter / len(alias_tokens)
        if inter >= 2:
            content_score = 0.50 * min(1.0, recall * 2.5)
    score += content_score

    # Guardrail: file-alone without function, line, or content must not exceed 0.40
    if file_hit and not func_hit and line_hit == 0 and content_score < 0.15:
        score = min(score, 0.40)
    return min(1.0, score)


def score(findings: list[dict], manifest_path: Path, threshold: float = 0.40) -> MatchResult:
    manifest = yaml.safe_load(manifest_path.read_text())
    bugs = manifest.get("confirmed_bugs", []) or []

    # Greedy best-match: each bug claimed by at most one finding.
    claims = []  # (similarity, finding_idx, bug_idx)
    for fi, f in enumerate(findings):
        for bi, b in enumerate(bugs):
            s = _similarity(f, b)
            if s >= threshold:
                claims.append((s, fi, bi))
    claims.sort(reverse=True)

    claimed_findings: set[int] = set()
    claimed_bugs: set[int] = set()
    caught: list[dict] = []
    per_bug_status: dict[str, str] = {b["id"]: "missed" for b in bugs}

    for sim, fi, bi in claims:
        if fi in claimed_findings or bi in claimed_bugs:
            continue
        claimed_findings.add(fi)
        claimed_bugs.add(bi)
        caught.append({
            "bug_id": bugs[bi]["id"],
            "severity": bugs[bi]["severity"],
            "similarity": round(sim, 3),
            "finding_summary": findings[fi].get("symptom", ""),
        })
        per_bug_status[bugs[bi]["id"]] = "caught"

    missed = [b for bi, b in enumerate(bugs) if bi not in claimed_bugs]
    unmatched = [f for fi, f in enumerate(findings) if fi not in claimed_findings]

    total = len(bugs) or 1
    caught_n = len(caught)
    recall = caught_n / total
    precision = (caught_n / len(findings)) if findings else 0.0

    sev_weight_total = sum(_SEV_WEIGHT.get(b["severity"], 1.0) for b in bugs) or 1.0
    sev_weight_caught = sum(_SEV_WEIGHT.get(c["severity"], 1.0) for c in caught)
    sev_weighted_recall = sev_weight_caught / sev_weight_total

    return MatchResult(
        recall=round(recall, 3),
        precision=round(precision, 3),
        severity_weighted_recall=round(sev_weighted_recall, 3),
        caught=caught,
        missed=[{"bug_id": b["id"], "severity": b["severity"], "symptom": b["symptom"]} for b in missed],
        unmatched_findings=[{"file": f.get("file"), "line_range": f.get("line_range"), "symptom": f.get("symptom")} for f in unmatched],
        per_bug_status=per_bug_status,
    )
