#!/usr/bin/env python3
"""Unified harness — single codex session, taxonomy scan + 6 perspectives.

User's insight (2026-04-20): instead of 2 separate agents (checklist + harness),
use 1 persistent session where turn 1 = taxonomy scan and turns 2-7 = focused
perspectives. Benefits:
  - Fixture loaded 1× (not 2×), saves ~160 KB input tokens
  - Perspectives aware of turn 1's taxonomy findings → can cross-validate or
    explicitly find NEW issues not caught by pattern match

Hypothesis: recall ≥ 0.67 (matching 2-separate-agent union).
Risk: anchoring bias (model says "already done" and shallow-scans turn 2-7).

Flow:
  turn 1 — load files + taxonomy scan (emit findings with taxonomy_id)
  turn 2 — focused pass: async/concurrency   (find NEW beyond turn 1)
  turn 3 — focused pass: error handling / silent failures
  turn 4 — focused pass: state / persistence / atomicity
  turn 5 — focused pass: validation / security
  turn 6 — focused pass: cross-file consistency / convention drift
  turn 7 — focused pass: budget / governance / observability
  turn 8 — final sweep "what did we miss?"
  turn 9 — merge all findings into structured YAML
"""
from __future__ import annotations

import argparse
import json
import os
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


TAXONOMY_BLOCK = """TAXONOMY of recurring bug patterns. Apply every code to every
relevant function, branch, and cross-file call path. Do not skip any code even
if your first scan found nothing.

[async / concurrency]
  AC-1 missing await — coroutine called without await
  AC-2 unhandled task exception — create_task without stored ref / done_callback
  AC-3 shared state race — read-modify-write across await without lock
  AC-4 sync blocking call in async def (time.sleep, requests, subprocess.run)
  AC-5 wrong lock type — threading.Lock in async / asyncio.Lock without async with
  AC-6 background thread started with no bounded join — APScheduler-style deadlock
[error handling / silent failure]
  EH-1 bare except swallowing CancelledError / KeyboardInterrupt
  EH-2 default value masks real failure (empty dict / None / "" returned on error)
  EH-3 except with no log, no metric, no alert
  EH-4 fallback producing silently incorrect result
  EH-5 error classification error (config vs transient treated identically)
[process / subprocess]
  PR-1 subprocess.run timeout does not kill process group
  PR-2 missing start_new_session before os.killpg
[state / persistence]
  ST-1 non-atomic write (no tmp file + os.replace)
  ST-2 atomic write cross-filesystem (tmp in different dir than target)
  ST-3 load path overwrites corrupt file without backup
  ST-4 stale-read — version hash not re-read inside tx
  ST-5 registry / cache eviction races worker thread writes
[validation / security]
  VS-1 path traversal — no realpath before allowlist prefix check
  VS-2 env var injection — no denylist on env_extra merge
  VS-3 subprocess shell=True with user-controlled input
  VS-4 SQL f-string injection
  VS-5 API key / token in URL query param instead of header
[config / schema]
  CF-1 reader key does not match schema key (cross-file naming mismatch)
  CF-2 config value validated only partially
  CF-3 default value silently applied because schema entry is missing
[budget / cost]
  BU-1 LLM call not wrapped in budget limiter
  BU-2 unbounded loop with no depth cap (BFS / retry chain)
  BU-3 unbounded retry with no cap on sleep or outer timeout honoring
[retry / HTTP]
  RT-1 substring HTTP status match (over-matches 429 / permanent 4xx)
  RT-2 transient errors raised instead of retried up to bounded N
  RT-3 retry sleep ignores outer timeout
[observability]
  OB-1 error logged without exc_info
  OB-2 repeated background-task failure not escalated to ERROR
  OB-3 counter / telemetry field declared but never populated
[lifecycle / status]
  LC-1 terminal status overwrites explicit cancel / intent state
  LC-2 non-terminal status survives restart (no orphaned conversion)
  LC-3 status flip before verifying the underlying effect
[polymorphism / dispatch]
  PD-1 hasattr on private attribute instead of isinstance dispatch
  PD-2 duck-typing ignores explicit type hierarchy
[governance / guard]
  GV-1 guard missing rationale / approval check on destructive action
  GV-2 destructive mutation before all validations complete
  GV-3 shadow / dry-run mode accidentally mutates real state
"""


TURN1_TAXONOMY_SCAN = """You will review the following Python source files in a
multi-turn persistent session. This is TURN 1 of the review.

{taxonomy_block}

Now:
1. Read the files below.
2. Apply every taxonomy code to every relevant function / branch / cross-file path.
3. For each match, emit a finding. Tag with the taxonomy code in the evidence field
   (e.g., "BU-1: classifier_tick calls llm.complete without _BudgetLimitedLLM wrapper...").
4. Output findings as structured YAML at the end of this turn.

Do not speculate about other bug categories — stay focused on taxonomy matches in
this turn. We will do focused category-by-category passes in later turns.

FILES:
{files_block}

{output_contract}
""".strip()


PERSPECTIVES = [
    ("async_concurrency",
     "Turn 2: focused pass on async/concurrency. You already did a taxonomy scan "
     "in turn 1 (AC-1..6). Now look for async/race issues in this codebase that "
     "are NOT covered by the taxonomy codes or that need cross-function context. "
     "Examples: specific asyncio.gather usage, specific lock acquisition order, "
     "specific shared state between pipelines. Emit findings block. Do NOT repeat "
     "findings you already emitted in turn 1."),
    ("error_handling",
     "Turn 3: focused pass on error handling and silent failures. You covered "
     "EH-1..5 in turn 1. Now: specific error paths, specific defaults, specific "
     "fallback chains in this codebase that are contextual not pattern-match. "
     "Emit findings. No duplicates from turn 1."),
    ("state_persistence",
     "Turn 4: focused pass on state, persistence, atomicity. ST-1..5 covered in "
     "turn 1. Now: specific tx boundaries, specific write sequences, specific "
     "registry/worker interactions. Emit findings. No duplicates from turn 1."),
    ("validation_security",
     "Turn 5: focused pass on validation and security. VS-1..5 covered. Now: "
     "specific validation gaps, specific trust boundaries, specific injection "
     "surfaces this codebase exposes. Emit findings. No duplicates from turn 1."),
    ("cross_file_consistency",
     "Turn 6: focused pass on cross-file consistency and convention drift. CF-1..3 "
     "and PD-1..2 covered in turn 1. Now: specific cross-file contracts, specific "
     "legacy-vs-new divergence, specific caller-callee key mismatches. Emit "
     "findings. No duplicates from turn 1."),
    ("budget_governance_observability",
     "Turn 7: focused pass on budget, governance, observability. BU-1..3, GV-1..3, "
     "OB-1..3 covered in turn 1. Now: specific budget paths, specific guard "
     "sequences, specific telemetry gaps. Emit findings. No duplicates from turn 1."),
]


FINAL_SWEEP_PROMPT = """Turn 8: brief final sweep. Reflect on turns 1-7. What
CATEGORY did you NOT apply? What would a senior engineer notice that you
skipped? What cross-cutting concern spans multiple categories? Add any late-caught
findings. Keep it tight."""


FINAL_MERGE_PROMPT = """Turn 9: merge ALL findings from turns 1-8 into a single
structured YAML block. Deduplicate aggressively across turns, keep the strongest
evidence for each distinct issue, assign severity S0/S1/S2.

Output ONLY the YAML block — no commentary before or after.

""" + prompts.OUTPUT_CONTRACT


class HarnessTurnError(RuntimeError):
    """Raised when a turn cannot be trusted — non-zero returncode, timeout,
    or empty output when a session_id was expected. Caller catches and decides
    whether to abort the full run or persist partial results."""


def _run_codex_exec(prompt: str, timeout: int = 900, resume_session: str | None = None):
    """Drive codex exec / codex exec resume via an optional docker container.

    Env vars:
      CODEX_CONTAINER       if set, run codex inside `docker exec -i $CONTAINER`.
                            Otherwise run codex directly on the host.
      CODEX_CONTAINER_PATH  PATH prefix to export inside the container
                            (default: empty — use container default).
      CODEX_WORKDIR         cd target before invoking codex (default: $PWD).
      CODEX_MODEL           model id (default: gpt-5.4).
    """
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
    try:
        proc = subprocess.run(
            cmd,
            input=prompt, capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        # Python only kills the outer child (docker/bash), not the in-container
        # codex process tree. Best-effort cleanup when a container is in play.
        elapsed = time.monotonic() - t0
        if container:
            try:
                subprocess.run(
                    ["docker", "exec", container, "pkill", "-TERM", "-f", "codex exec"],
                    capture_output=True, timeout=10,
                )
            except Exception:  # noqa: BLE001 — cleanup is best-effort
                pass
        raise HarnessTurnError(
            f"timeout after {elapsed:.0f}s; docker cleanup attempted"
        ) from exc
    elapsed = time.monotonic() - t0
    # F-003: treat non-zero exit as failure — empty stdout + exit=1 (container
    # dead, OOM, codex crash) previously became a silent "0 findings" run.
    if proc.returncode != 0:
        stderr_tail = proc.stderr[-500:] if proc.stderr else "<empty stderr>"
        raise HarnessTurnError(
            f"docker exec returncode={proc.returncode}; stderr tail: {stderr_tail}"
        )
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

    out_dir = BENCH_ROOT / "results" / args.run_id / args.fixture / "codex_high__unified_harness" / args.replica
    out_dir.mkdir(parents=True, exist_ok=True)

    turn_log = []
    total_elapsed = 0.0

    # F-004: wrap each turn. Partial progress must be durable so the benchmark
    # framework can tell "crashed at turn 5" from "never ran". On failure we
    # persist metadata with the last completed turn and return nonzero.
    def _persist_failure(exit_code: int, failure_msg: str, last_good_stdout: str = "") -> None:
        # best-effort findings from the most recent successful merge attempt
        blob = normalize.extract_findings(last_good_stdout) if last_good_stdout else {"findings": [], "design_objections": [], "notes": ""}
        (out_dir / "findings.yaml").write_text(yaml.safe_dump(blob, sort_keys=False))
        meta = {
            "fixture": args.fixture,
            "strategy": "unified_harness",
            "model": "codex_high",
            "provider": "unified_harness_orchestrator",
            "model_id": "gpt-5.4-high",
            "elapsed_seconds": round(total_elapsed, 2),
            "exit_code": exit_code,
            "failure": failure_msg,
            "findings_count": len(blob.get("findings", [])),
            "parse_error": blob.get("raw_parse_error"),
            "run_id": args.run_id,
            "replica": args.replica,
            "session_id": session_id,
            "turn_count": len(turn_log),
            "turns": turn_log,
        }
        (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2))

    session_id = None

    # Turn 1: taxonomy scan + file load in single shot
    turn1_prompt = TURN1_TAXONOMY_SCAN.format(
        taxonomy_block=TAXONOMY_BLOCK,
        files_block=files_block,
        output_contract=prompts.OUTPUT_CONTRACT,
    )
    print(f"[turn 1] taxonomy scan ({len(turn1_prompt)} bytes)", flush=True)
    try:
        stdout, stderr, session_id, elapsed = _run_codex_exec(turn1_prompt, timeout=900)
    except HarnessTurnError as exc:
        print(f"[fail] turn 1 failed: {exc}", flush=True)
        (out_dir / "turn_01_taxonomy.txt").write_text(f"<turn 1 failed: {exc}>")
        _persist_failure(2, f"turn_1_failed: {exc}")
        return 2
    total_elapsed += elapsed
    turn_log.append({"turn": 1, "name": "taxonomy_scan", "elapsed": round(elapsed, 1), "session_id": session_id})
    (out_dir / "turn_01_taxonomy.txt").write_text(stdout)
    if not session_id:
        print(f"[fail] no session_id from turn 1", flush=True)
        _persist_failure(2, "turn_1_no_session_id")
        return 2
    print(f"[turn 1] session_id={session_id} elapsed={elapsed:.0f}s")

    last_stdout = stdout

    def _run_turn(turn_num: int, name: str, pprompt: str, turn_timeout: int) -> bool:
        nonlocal total_elapsed, last_stdout
        print(f"[turn {turn_num}] {name}", flush=True)
        try:
            t_stdout, _, _, t_elapsed = _run_codex_exec(pprompt, timeout=turn_timeout, resume_session=session_id)
        except HarnessTurnError as exc:
            print(f"[fail] turn {turn_num} failed: {exc}", flush=True)
            (out_dir / f"turn_{turn_num:02d}_{name}.txt").write_text(f"<turn {turn_num} failed: {exc}>")
            return False
        total_elapsed += t_elapsed
        turn_log.append({"turn": turn_num, "name": name, "elapsed": round(t_elapsed, 1)})
        (out_dir / f"turn_{turn_num:02d}_{name}.txt").write_text(t_stdout)
        last_stdout = t_stdout
        return True

    # Turns 2-7: 6 focused perspectives
    for i, (p_name, p_prompt) in enumerate(PERSPECTIVES, start=2):
        if not _run_turn(i, p_name, p_prompt, turn_timeout=600):
            _persist_failure(3, f"turn_{i}_failed", last_good_stdout=last_stdout)
            return 3

    # Turn 8: final sweep
    if not _run_turn(8, "final_sweep", FINAL_SWEEP_PROMPT, turn_timeout=600):
        _persist_failure(3, "turn_8_failed", last_good_stdout=last_stdout)
        return 3

    # Turn 9: merge
    if not _run_turn(9, "merge", FINAL_MERGE_PROMPT, turn_timeout=600):
        _persist_failure(3, "turn_9_failed", last_good_stdout=last_stdout)
        return 3

    # Turn 9's stdout is the canonical merged findings block
    (out_dir / "raw_stdout.txt").write_text(last_stdout)
    findings_blob = normalize.extract_findings(last_stdout)
    (out_dir / "findings.yaml").write_text(yaml.safe_dump(findings_blob, sort_keys=False))
    meta = {
        "fixture": args.fixture,
        "strategy": "unified_harness",
        "model": "codex_high",
        "provider": "unified_harness_orchestrator",
        "model_id": "gpt-5.4-high",
        "elapsed_seconds": round(total_elapsed, 2),
        "exit_code": 0,
        "findings_count": len(findings_blob["findings"]),
        "parse_error": findings_blob.get("raw_parse_error"),
        "run_id": args.run_id,
        "replica": args.replica,
        "session_id": session_id,
        "turn_count": len(turn_log),
        "turns": turn_log,
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2))
    print(f"[ok] unified_harness {args.replica}: {meta['findings_count']} findings, "
          f"{meta['elapsed_seconds']}s, {len(turn_log)} turns", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
