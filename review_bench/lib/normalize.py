# AX: SCRIPT | SUM: parse llm findings, prefer yaml fence, fallback yaml/regex recovery, coerce findings schema | SIG: v1
"""Extract YAML findings block from LLM output; tolerate fencing variation."""
from __future__ import annotations

import re
from typing import Any

import yaml


_FENCE_RE = re.compile(r"```(?:yaml|yml)?\s*\n(.*?)\n```", re.DOTALL)


def extract_findings(raw: str) -> dict[str, Any]:
    """Return dict with keys findings, design_objections, notes; empty lists on parse failure.

    Strategy:
    1. Prefer last ```yaml``` fence — reviewers often think aloud first, then emit.
    2. Fall back to first 'findings:' top-level key.
    3. On total parse failure return empty lists with raw_parse_error set.
    """
    result: dict[str, Any] = {"findings": [], "design_objections": [], "notes": "", "raw_parse_error": None}
    text = raw.strip()

    # 1. fenced blocks, take the last one that parses cleanly
    for match in reversed(list(_FENCE_RE.finditer(text))):
        body = match.group(1)
        try:
            parsed = yaml.safe_load(body)
        except yaml.YAMLError:
            continue
        if isinstance(parsed, dict) and ("findings" in parsed or "design_objections" in parsed):
            result.update(_coerce(parsed))
            return result

    # 2. try parsing the whole text
    try:
        parsed = yaml.safe_load(text)
        if isinstance(parsed, dict) and ("findings" in parsed or "design_objections" in parsed):
            result.update(_coerce(parsed))
            return result
    except yaml.YAMLError:
        pass

    # 3. try substring from first "findings:" to end
    idx = text.find("\nfindings:")
    if idx >= 0:
        try:
            parsed = yaml.safe_load(text[idx + 1:])
            if isinstance(parsed, dict):
                result.update(_coerce(parsed))
                return result
        except yaml.YAMLError as exc:
            result["raw_parse_error"] = str(exc)[:500]
    else:
        result["raw_parse_error"] = "no findings block detected"

    # 4. Regex fallback — extract finding-by-finding when YAML chokes on inline quotes.
    findings = _regex_extract_findings(text)
    if findings:
        result["findings"] = findings
        if result["raw_parse_error"]:
            result["raw_parse_error"] = f"yaml failed, regex fallback recovered {len(findings)} findings: {result['raw_parse_error']}"
    return result


# Split on the next `- id:` (or end of file); greedy match captures everything in between.
_FINDING_SPLIT_RE = re.compile(
    r"^\s*-\s+id:\s*(?P<id>\S+)\s*$",
    re.MULTILINE,
)


def _regex_extract_findings(text: str) -> list[dict]:
    """Brute-force extractor: split the text on `- id: X` boundaries, then for
    each block pull a few known fields with single-line regex. Multi-line
    values (YAML `|` blocks) get truncated to their first line, which is
    enough for scoring (aliases still match on keywords).
    """
    # Stop at design_objections or notes or end fence.
    cut = len(text)
    for marker in ("\ndesign_objections:", "\nnotes:", "\n```\n", "\n```"):
        idx = text.find(marker)
        if idx > 0:
            cut = min(cut, idx)
    body = text[:cut]

    matches = list(_FINDING_SPLIT_RE.finditer(body))
    if not matches:
        return []
    out: list[dict] = []
    for i, m in enumerate(matches):
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        block = body[start:end]
        fields: dict = {"id": m.group("id")}
        for key in ("file", "severity", "confidence", "symptom", "invariant_violated", "evidence", "patch_intent"):
            val = _extract_field(block, key)
            if val is not None:
                fields[key] = val
        # line_range special
        lr = _extract_line_range(block)
        if lr is not None:
            fields["line_range"] = lr
        out.append(_coerce_finding(fields, i))
    return out


def _extract_field(block: str, key: str) -> str | None:
    # match "    key: value" on its own line; value runs to end of line.
    pat = re.compile(rf"^\s+{re.escape(key)}:\s*(.+?)\s*$", re.MULTILINE)
    m = pat.search(block)
    if not m:
        return None
    v = m.group(1).strip()
    # strip yaml block markers |, >, quotes
    if v in ("|", ">", "|-", ">-"):
        # try to take the next non-empty line as the value
        idx = m.end()
        rest = block[idx:].lstrip("\n")
        first_line = rest.split("\n", 1)[0].strip()
        return first_line
    return v.strip("\"'")


def _extract_line_range(block: str) -> list[int] | None:
    m = re.search(r"^\s+line_range:\s*(.+?)\s*$", block, re.MULTILINE)
    if not m:
        return None
    raw = m.group(1).strip()
    if raw.startswith("["):
        try:
            import ast
            parsed = ast.literal_eval(raw)
            return [int(parsed[0]), int(parsed[-1])]
        except Exception:
            return [0, 0]
    if raw.isdigit():
        return [int(raw), int(raw)]
    # multi-line list case: `  line_range:\n    - 1116\n    - 1152`
    after = block[m.end():].lstrip("\n")
    nums = re.findall(r"^\s+-\s+(\d+)\s*$", after, re.MULTILINE)
    if nums:
        return [int(nums[0]), int(nums[-1])]
    return [0, 0]


def _coerce_confidence(val) -> float:
    """0.0 is a legitimate low-confidence signal (reviewer's explicit 'skip this');
    only None/missing falls back to 0.7. Non-numeric strings (e.g., 'high') fall
    back safely instead of raising ValueError."""
    if val is None:
        return 0.7
    try:
        return float(val)
    except (TypeError, ValueError):
        return 0.7


def _coerce_finding(item: dict, idx: int) -> dict:
    return {
        "id": str(item.get("id") or f"F-{idx+1:03d}"),
        "file": str(item.get("file", "")),
        "line_range": _coerce_line_range(item.get("line_range") or item.get("line")),
        "severity": str(item.get("severity", "S1")).upper(),
        "confidence": _coerce_confidence(item.get("confidence")),
        "symptom": str(item.get("symptom", ""))[:600],
        "invariant_violated": str(item.get("invariant_violated", ""))[:600],
        "evidence": str(item.get("evidence", ""))[:1500],
        "patch_intent": str(item.get("patch_intent", ""))[:400],
    }


def _coerce(parsed: dict) -> dict:
    findings = parsed.get("findings") or []
    if not isinstance(findings, list):
        findings = []
    normalized = []
    for idx, item in enumerate(findings):
        if not isinstance(item, dict):
            continue
        normalized.append(_coerce_finding(item, idx))
    return {
        "findings": normalized,
        "design_objections": parsed.get("design_objections") or [],
        "notes": str(parsed.get("notes") or "")[:2000],
    }


def _coerce_line_range(val) -> list[int]:
    if isinstance(val, list) and len(val) >= 2:
        try:
            return [int(val[0]), int(val[1])]
        except (TypeError, ValueError):
            pass
    if isinstance(val, int):
        return [val, val]
    if isinstance(val, str) and val.strip().isdigit():
        n = int(val.strip())
        return [n, n]
    return [0, 0]
