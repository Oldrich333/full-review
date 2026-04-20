# AX: SCRIPT | SUM: define review prompt templates, encode modes, embed output contract, inject file blocks | SIG: v1
"""Prompt-strategy templates. Each takes fixture files and returns a full prompt.

Strategies intentionally phrased without commanding language ("must", "never") per
memory/feedback_prompts_context_not_directives.md — descriptive context, explicit
output contract.
"""
from __future__ import annotations

OUTPUT_CONTRACT = """
Output format: a single YAML block (no prose before or after) matching this shape:

```yaml
findings:
  - id: F-001
    file: <basename>
    line_range: [<start>, <end>]
    severity: S0|S1|S2
    confidence: 0.0-1.0
    symptom: <one-sentence observable effect>
    invariant_violated: <contract in one sentence>
    evidence: <concrete trace, code reference, or counterexample>
    patch_intent: <minimal change description, no code>
design_objections:
  - file: <basename>
    line: <int>
    note: <looks by-design but worth flagging to leader>
notes: <free-form reviewer notes, optional>
```

Leave lists empty (`[]`) if you have nothing to report. Do not fabricate findings
to fill the list. Prefer fewer high-evidence findings over many vague ones.
"""

FREE_FORM = """You are reviewing Python source files for bugs, logic errors,
race conditions, and silent failures. The files are provided below in full.

Read carefully, think about runtime behavior across await boundaries, cross-file
state, and cold-start edge cases. Report every real issue you find with enough
evidence that a maintainer could reproduce or act on it.

FILES:
{files_block}

{output_contract}
""".strip()


FORCED_ENUMERATION = """You are reviewing Python source files. The review has
a breadth bias: you will enumerate every function, class, and significant branch
in a table, then for each entry answer whether it contains any bug.

First produce a table with columns: file, unit (function/class/branch), line,
any_bug (y/n), bug_summary (if y, one line). Cover every unit; do not skip.

Then restate findings as structured output below.

FILES:
{files_block}

{output_contract}
""".strip()


NEGATIVE_SPACE = """You are reviewing Python source files with a bias toward
what is MISSING. For each function and cross-file path, ask:

- Is there a missing await, missing lock, missing release, missing cleanup?
- Is there a missing error-handling branch for a realistic failure?
- Is there a missing status propagation, missing idempotency guard, missing
  bounds check?
- Is there state that should be reset but is not, or initialization that
  assumes a state that may not hold on cold start / restart / partial failure?
- Is there a caller/callee contract that is silently relied upon without validation?

Report concrete missing-behavior findings with the evidence trace.

FILES:
{files_block}

{output_contract}
""".strip()


TWO_PASS = """You are reviewing Python source files in two passes.

PASS 1 — Enumerate: list every suspicion you have, however minor, about any
function or branch. Include weak signals. Do not deduplicate, do not classify,
do not reject anything yet.

PASS 2 — Consolidate: for each suspicion from pass 1, state (a) evidence or
counterexample, (b) severity S0/S1/S2, (c) whether to keep as finding, merge
with another, or drop as noise. Output only the final kept findings in the
structured block.

Pass 1 may be a brief scratchpad in plain text; pass 2 must end in the structured
YAML block.

FILES:
{files_block}

{output_contract}
""".strip()


CHECKLIST = """You are reviewing Python source files against a fixed bug taxonomy.
Each taxonomy code lists a recurring bug pattern. For every occurrence you
spot in the files, emit one finding tagged with the matching code.

TAXONOMY (apply every code against every relevant function, branch, and
cross-file call path — do not skip any code even if your first scan found
nothing):

[async / concurrency]
  AC-1 missing await — coroutine called without await (returns coroutine object)
  AC-2 unhandled task exception — create_task without stored ref / done_callback
  AC-3 shared state race — read-modify-write across await without lock
  AC-4 sync blocking call in async def (time.sleep, requests, subprocess.run, open)
  AC-5 wrong lock type — threading.Lock in async code / asyncio.Lock without async with
  AC-6 background thread started with no bounded join — APScheduler-style deadlock
[error handling / silent failure]
  EH-1 bare except swallowing CancelledError / KeyboardInterrupt / SystemExit
  EH-2 default value masks real failure (empty dict / None / "" returned on error)
  EH-3 except with no log, no metric, no alert
  EH-4 fallback producing silently incorrect result
  EH-5 error classification error (config vs transient treated identically)
[process / subprocess]
  PR-1 subprocess.run timeout does not kill process group (orphaned children)
  PR-2 missing start_new_session before os.killpg (kills wrong pg)
  PR-3 zombie / orphan process path
[state / persistence]
  ST-1 non-atomic write (no tmp file + os.replace)
  ST-2 atomic write cross-filesystem (tmp in different dir than target)
  ST-3 load path overwrites corrupt file without backup
  ST-4 stale-read — version hash not re-read inside tx
  ST-5 registry / cache eviction races worker thread writes
[validation / security]
  VS-1 path traversal — no realpath before allowlist prefix check
  VS-2 env var injection — no denylist on env_extra merge (LD_PRELOAD, PYTHONPATH, PATH)
  VS-3 subprocess shell=True with user-controlled input
  VS-4 SQL f-string / .format injection
  VS-5 API key or token in URL query param instead of header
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
  LC-3 status flip before verifying the underlying effect (kill flagged success without checking outcome)
[polymorphism / dispatch]
  PD-1 hasattr on private attribute instead of isinstance dispatch
  PD-2 duck-typing ignores explicit type hierarchy
[governance / guard]
  GV-1 guard missing rationale / approval check on destructive action
  GV-2 destructive mutation before all validations complete (partial-fail trace noise)
  GV-3 shadow / dry-run mode accidentally mutates real state

For every match you find, emit a finding. Use the taxonomy code in the
`evidence` field so the reader can trace which code fired.

FILES:
{files_block}

{output_contract}
""".strip()


INVARIANT_FIRST = """You are reviewing Python source files by first inferring
their intended invariants and contracts, then checking every changed or
cross-file path against those invariants.

STEP 1 — For each module and each public function, write 1-3 intended
invariants you can infer from the code, tests (if present), and naming.
Examples of invariant shapes:
  - "every _acquire_X has matching _release_X in finally"
  - "status field only transitions in this directed graph: running -> ok / error / timeout / cancelled / cancel_pending"
  - "any path-validation function must realpath before allowlist check"
  - "persistence is atomic — tmp file in same dir, os.replace at end"
  - "this key is read under the same name it is written under"

STEP 2 — For each invariant, walk the code and find every concrete case
where the invariant could be violated: cold start, restart, partial failure,
concurrent access, cross-file caller using the wrong contract.

STEP 3 — Emit a finding for every violation with the invariant name and the
counterexample trace.

Steps 1 and 2 may be brief scratchpad in plain text; step 3 must end in the
structured YAML block.

FILES:
{files_block}

{output_contract}
""".strip()


PLAN_AND_EXECUTE = """You are a senior code reviewer. You work iteratively — like
you would on any non-trivial task: first plan, then execute each step with focused
attention, one at a time.

PHASE 1 — PLAN (plain text)
Read the files below, then write a numbered review plan listing 6-10 distinct
review perspectives you will apply. Each perspective should be a self-contained
"mental pass" with a clear scope (e.g., "async/concurrency", "error handling and
silent failures", "state persistence and atomicity", "validation and security",
"cross-file consistency and convention drift", "performance and algorithmic caps",
"observability and telemetry", etc.). Do not start finding bugs in the plan —
just enumerate the perspectives.

PHASE 2 — EXECUTE (plain text, one section per perspective)
For each perspective in your plan, do a focused pass. Use a header like
"=== Perspective 1: <name> ===" and list every issue you find. Treat each pass
as its own task; do not mix perspectives. Between passes, pause and reset your
attention. Be thorough — completeness within one perspective is more valuable
than breadth across many.

PHASE 3 — FINAL SWEEP (plain text, before YAML)
Ask yourself: "What did I miss? What perspective did I not apply? What would a
senior engineer notice that I skipped?" Add any late-caught findings.

PHASE 4 — MERGE
Deduplicate and emit the final structured YAML block.

FILES:
{files_block}

{output_contract}
""".strip()


MULTI_ROLE = """You are reviewing Python source files through FIVE explicit roles
in a single pass. Give each role its own distinct section and attention — do not
blur them.

ROLE 1 — Logic / correctness reviewer
Look for off-by-one, wrong boolean logic, unhandled None, type coercion bugs,
boundary errors, self-referential loops.

ROLE 2 — Silent-failure hunter
Operations that succeed in code but fail in effect: except blocks that swallow
and continue, default values masking real problems, fallback producing incorrect
result, auto-retry missing, error classification wrong.

ROLE 3 — Concurrency / race reviewer
Async await boundaries, lock discipline, shared state read-modify-write, sync
blocking in async, background tasks without join/timeout, start_new_session
+ killpg, registry eviction races, persistence atomicity.

ROLE 4 — Security / validation reviewer
SQL f-string injection, command injection (shell=True + user input), hardcoded
secrets, missing auth, path traversal (no realpath before allowlist), env var
injection (env_extra merge without denylist), API key in URL query.

ROLE 5 — Architecture / consistency reviewer
Cross-file convention drift (reader/writer key mismatch), polymorphism
(isinstance vs hasattr), governance guards (rationale + approval), budget
wrappers missing on new code paths that legacy had, dead telemetry fields.

For each role, walk the files and emit findings. Merge + dedupe + emit structured
YAML at the end.

FILES:
{files_block}

{output_contract}
""".strip()


# === Actual /full-review skill reviewer prompts (extracted verbatim from
# ~/.claude/skills/full-review/SKILL.md on 2026-04-20). These simulate what
# each phase-1 reviewer agent sees when /full-review runs today. ===

FR_LOGIC_REVIEWER = """Review the following files for bugs, logic errors, security vulnerabilities.
Read FULL files, not just diffs. Think about runtime behavior.

Focus areas by priority:
1. Off-by-one, boundary, wrong boolean logic
2. Race conditions across await boundaries
3. Unhandled None/empty returns propagating
4. Type mismatches, implicit coercions
5. Mutable default arguments
6. asyncio.gather without return_exceptions check
7. Self-referential loops (output feeds back as input)
8. Session/state sharing across unrelated pipelines
9. CRITICAL — UNWIRED WORK: For every new function/class defined in the diff,
   grep for its name across the ENTIRE codebase. If it has ZERO call sites outside
   its own definition and tests, flag it as S0 UNWIRED. This catches the pattern where
   an agent writes a function but forgets to wire it into the system.
   Also check: if a base/shared module was redesigned, are ALL downstream consumers updated?
   A redesign that doesn't propagate to consumers is cosmetic — zero runtime effect.
Confidence threshold: 0.8. Only report findings >= 80%.

FILES:
{files_block}

{output_contract}
""".strip()


FR_SILENT_FAILURE_HUNTER = """Review the following files for silent failures and inadequate error handling.

Hunt for:
1. Operations that succeed in code but fail in effect
2. except blocks that swallow and continue
3. Default values masking real problems
4. Fallback behavior producing incorrect results
5. Error classification errors (config error vs transient)
6. Tag/state persistence before validation gate
7. Temporal gaps (auto_tag removed → artifacts invisible until cycle)
8. Cross-provider error handling differences
For each: explain WHY the failure is silent (no exception, no log, no alert).

FILES:
{files_block}

{output_contract}
""".strip()


FR_INDEPENDENT_REVIEWER = """Review the following files for bugs, logic errors, security issues, and architectural problems.
Focus on cross-file issues, session sharing, and state management.

CRITICAL CHECK: for every new function or class, grep the codebase for call sites.
If a function was created but has zero callers outside its own definition and tests,
report S0 integration gap. Also check whether shared/base module redesigns were
propagated to all downstream consumers.

Provide only findings with file:line references.

FILES:
{files_block}

{output_contract}
""".strip()


FR_SECURITY_REVIEWER = """Security audit of the following files.

Check:
1. SQL injection (f-strings in queries, unsanitized params)
2. Command injection (subprocess with shell=True + user input)
3. Hardcoded secrets (API keys, passwords, tokens in code)
4. HMAC/signature format mismatches across providers
5. Missing auth checks on endpoints
6. Sensitive data in logs or error messages
7. API keys/tokens passed in URL query params instead of HTTP headers (?key=, ?access_token=, ?secret=)
   Keys in URLs leak via access logs, error logs, PHP warnings, browser output.
   Fix: use headers (x-goog-api-key, Authorization: Bearer, X-Custom-Header)
Report with OWASP category reference.

FILES:
{files_block}

{output_contract}
""".strip()


STRATEGIES = {
    "free_form": FREE_FORM,
    "forced_enumeration": FORCED_ENUMERATION,
    "negative_space": NEGATIVE_SPACE,
    "two_pass": TWO_PASS,
    "checklist": CHECKLIST,
    "invariant_first": INVARIANT_FIRST,
    "plan_and_execute": PLAN_AND_EXECUTE,
    "multi_role": MULTI_ROLE,
    "fr_logic": FR_LOGIC_REVIEWER,
    "fr_silent_failure": FR_SILENT_FAILURE_HUNTER,
    "fr_independent": FR_INDEPENDENT_REVIEWER,
    "fr_security": FR_SECURITY_REVIEWER,
}


def build_prompt(strategy: str, files: dict[str, str]) -> str:
    template = STRATEGIES[strategy]
    files_block = "\n\n".join(
        f"=== FILE: {name} ({len(body.splitlines())} lines) ===\n{body}"
        for name, body in files.items()
    )
    return template.format(files_block=files_block, output_contract=OUTPUT_CONTRACT)
