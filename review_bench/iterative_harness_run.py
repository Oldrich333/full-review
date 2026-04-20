# AX: SCRIPT | SUM: load fixtures, run 9 turns, dispatch perspective prompts, extract findings, emit yaml | SIG: v1
#!/usr/bin/env python3
"""Iterative multi-turn review harness.

Hypothesis: splitting the review across multiple turns of a persistent codex
session preserves context (same files, same session) but gives each review
perspective its own fresh attention budget — unlike `multi_role` single-shot
where 5 perspectives compete for one attention pass.

Flow:
  turn 1 — load files + write a 6-perspective plan (we enforce the 6 perspectives)
  turn 2 — execute perspective 1 (async/concurrency)
  turn 3 — execute perspective 2 (error handling / silent failures)
  turn 4 — execute perspective 3 (state/persistence/atomicity)
  turn 5 — execute perspective 4 (validation/security)
  turn 6 — execute perspective 5 (cross-file consistency, convention drift)
  turn 7 — execute perspective 6 (budget/governance/observability)
  turn 8 — final sweep "what did we miss?"
  turn 9 — merge findings into structured YAML

Only turn 9 output is parsed for scoring; turns 2-8 accumulate context inside
the codex session and feed the final merge.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from lib import normalize, prompts


BENCH_ROOT = Path(__file__).parent
_SESSION_ID_RE = re.compile(r"session id:\s*([a-f0-9-]{30,})")


PERSPECTIVES = [
    ("async/concurrency",
     "Apply ONE focused pass: async/concurrency. Look for missing await, "
     "unhandled task exceptions, shared-state races across await, sync blocking "
     "in async def, wrong lock type, background threads without bounded join, "
     "fire-and-forget create_task. For each issue found, emit a finding block "
     "with file, line_range, severity, symptom, invariant_violated, evidence, "
     "patch_intent. Nothing else — no summary, no YAML yet."),
    ("error handling / silent failures",
     "Apply ONE focused pass: error handling and silent failures. Look for "
     "bare except swallowing CancelledError, except with no log/metric, default "
     "values masking real failures, fallback producing silently incorrect "
     "result, error classification confusing config vs transient, retry missing. "
     "Emit findings. Nothing else."),
    ("state / persistence / atomicity",
     "Apply ONE focused pass: state and persistence. Look for non-atomic writes, "
     "cross-filesystem os.replace, load-path overwriting corrupt file without "
     "backup, stale-read (version_hash not re-read inside tx), registry eviction "
     "races, tmp-file placement wrong. Emit findings."),
    ("validation / security",
     "Apply ONE focused pass: validation and security. Look for path traversal "
     "(no realpath + allowlist), env_extra merge without denylist (LD_PRELOAD, "
     "PYTHONPATH, PATH), SQL f-string injection, subprocess shell=True with "
     "user input, hardcoded secrets, API key in URL query. Emit findings."),
    ("cross-file consistency / convention drift",
     "Apply ONE focused pass: cross-file consistency. Look for reader key not "
     "matching schema key, legacy pipeline used wrapper X, new pipeline does "
     "not — convention drift. hasattr vs isinstance dispatch. Retry path not "
     "force-fresh on stale_read_conflict. Emit findings."),
    ("budget / governance / observability",
     "Apply ONE focused pass: budget, governance, observability. Look for LLM "
     "calls not wrapped in budget limiter that legacy wrapped. Unbounded BFS "
     "without depth cap. Governance guards missing rationale + approval check. "
     "Telemetry fields declared but never populated. Errors logged without "
     "exc_info. Emit findings."),
]


FINAL_MERGE_PROMPT = """Now merge ALL findings from the six perspectives above
into a single structured YAML block. Deduplicate across perspectives, keep the
strongest evidence for each distinct issue, assign severity S0/S1/S2 per your
best judgment.

Output ONLY the YAML block — no commentary before or after.

""" + prompts.OUTPUT_CONTRACT


FINAL_SWEEP_PROMPT = """Brief final sweep before merging. Reflect on the six
perspectives you just completed — what category of issue did you NOT apply?
What would a senior engineer notice that you skipped? Add any late-caught
findings here (same block format). Keep it tight."""


def _run_codex_exec(prompt: str, timeout: int = 900, resume_session: str | None = None):
    """Return (stdout, stderr, session_id_or_None, elapsed).

    Env vars: CODEX_CONTAINER, CODEX_CONTAINER_PATH, CODEX_WORKDIR, CODEX_MODEL.
    See unified_harness_run.py for details.
    """
    import os
    container = os.environ.get("CODEX_CONTAINER", "")
    path_prefix = os.environ.get("CODEX_CONTAINER_PATH", "")
    workdir = os.environ.get("CODEX_WORKDIR", os.getcwd())
    model = os.environ.get("CODEX_MODEL", "gpt-5.4")
    path_export = f"export PATH={path_prefix}:$PATH && " if path_prefix else ""
    if resume_session:
        inner = f"{path_export}cd {workdir} && codex exec resume {resume_session} --model {model} -c 'sandbox_mode=\"danger-full-access\"' --skip-git-repo-check -"
    else:
        inner = f"{path_export}cd {workdir} && codex exec --model {model} -s danger-full-access --skip-git-repo-check -"
    if container:
        cmd = ["docker", "exec", "-i", container, "bash", "-lc", inner]
    else:
        cmd = ["bash", "-lc", inner]
    t0 = time.monotonic()
    proc = subprocess.run(
        cmd,
        input=prompt, capture_output=True, text=True, timeout=timeout,
    )
    elapsed = time.monotonic() - t0
    session_id = None
    for src in (proc.stderr, proc.stdout):
        m = _SESSION_ID_RE.search(src)
        if m:
            session_id = m.group(1)
            break
    return proc.stdout, proc.stderr, session_id, elapsed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", required=True)
    ap.add_argument("--run-id", default=time.strftime("%Y-%m-%d_%H%M%S"))
    ap.add_argument("--replica", default="r1")
    args = ap.parse_args()

    fdir = BENCH_ROOT / "fixtures" / args.fixture
    files = {py.name: py.read_text() for py in sorted(fdir.glob("*.py"))}
    files_block = "\n\n".join(
        f"=== FILE: {name} ({len(body.splitlines())} lines) ===\n{body}"
        for name, body in files.items()
    )

    out_dir = BENCH_ROOT / "results" / args.run_id / args.fixture / "codex_high__iterative_harness" / args.replica
    out_dir.mkdir(parents=True, exist_ok=True)

    turn_log = []
    total_elapsed = 0.0

    # Turn 1 — load files + setup
    turn1_prompt = f"""You will review the following Python source files across
six focused perspectives, ONE PER TURN. I will prompt you for each perspective.

For now, just read the files and acknowledge. Do NOT start reviewing yet.

FILES:
{files_block}

Acknowledge in one sentence that you have loaded the files and are ready."""

    print(f"[turn 1] load files + setup ({len(turn1_prompt)} bytes)", flush=True)
    stdout, stderr, session_id, elapsed = _run_codex_exec(turn1_prompt, timeout=600)
    total_elapsed += elapsed
    turn_log.append({"turn": 1, "name": "load", "elapsed": round(elapsed, 1), "session_id": session_id})
    (out_dir / "turn_01_load.txt").write_text(stdout)
    if not session_id:
        print(f"[fail] no session_id extracted from turn 1 output", flush=True)
        (out_dir / "error.txt").write_text("no session_id")
        return 2
    print(f"[turn 1] session_id={session_id} elapsed={elapsed:.0f}s")

    # Turns 2-7 — one perspective each
    for i, (name, pprompt) in enumerate(PERSPECTIVES, start=2):
        print(f"[turn {i}] {name}", flush=True)
        stdout, stderr, _, elapsed = _run_codex_exec(pprompt, timeout=600, resume_session=session_id)
        total_elapsed += elapsed
        turn_log.append({"turn": i, "name": name, "elapsed": round(elapsed, 1)})
        (out_dir / f"turn_{i:02d}_{name.split('/')[0].replace(' ','_')}.txt").write_text(stdout)

    # Turn 8 — final sweep
    print(f"[turn 8] final sweep", flush=True)
    stdout, stderr, _, elapsed = _run_codex_exec(FINAL_SWEEP_PROMPT, timeout=600, resume_session=session_id)
    total_elapsed += elapsed
    turn_log.append({"turn": 8, "name": "final_sweep", "elapsed": round(elapsed, 1)})
    (out_dir / "turn_08_final_sweep.txt").write_text(stdout)

    # Turn 9 — merge into YAML
    print(f"[turn 9] merge to YAML", flush=True)
    stdout, stderr, _, elapsed = _run_codex_exec(FINAL_MERGE_PROMPT, timeout=600, resume_session=session_id)
    total_elapsed += elapsed
    turn_log.append({"turn": 9, "name": "merge", "elapsed": round(elapsed, 1)})
    (out_dir / "turn_09_merge.txt").write_text(stdout)
    (out_dir / "raw_stdout.txt").write_text(stdout)  # for renormalize compat

    findings_blob = normalize.extract_findings(stdout)
    (out_dir / "findings.yaml").write_text(yaml.safe_dump(findings_blob, sort_keys=False))
    meta = {
        "fixture": args.fixture,
        "strategy": "iterative_harness",
        "model": "codex_high",
        "provider": "iterative_harness_orchestrator",
        "model_id": "gpt-5.4-high",
        "elapsed_seconds": round(total_elapsed, 2),
        "exit_code": 0,
        "tokens_in": None,
        "tokens_out": None,
        "findings_count": len(findings_blob["findings"]),
        "parse_error": findings_blob.get("raw_parse_error"),
        "run_id": args.run_id,
        "replica": args.replica,
        "session_id": session_id,
        "turn_count": len(turn_log),
        "turns": turn_log,
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2))
    print(f"[ok] iterative_harness {args.replica}: {meta['findings_count']} findings, "
          f"{meta['elapsed_seconds']}s, {len(turn_log)} turns", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
