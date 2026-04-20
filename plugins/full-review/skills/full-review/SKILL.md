---
name: full-review
description: "Code review skill — unified_harness reviewer (single persistent LLM session, taxonomy scan + 6 focused perspectives). 2-round workflow: author R1 self-review, then cross-family R2 external review. Measured 0.80-0.87 recall on benchmark fixtures vs 0.40 baseline for parallel-specialist approaches."
version: "4.0.0"
triggers:
  - "/full-review"
  - "review the code"
  - "run full review"
  - "code review"
---

# /full-review — code review skill

```yaml
purpose: find bugs in a Python diff/file-set with predictable recall at predictable cost
scope: Python 3.11+ async codebases
core_finding:
  benchmark: 15 confirmed bugs in librarian fixture
  winner: unified_harness (1 LLM session, 9 turns, taxonomy scan + 6 perspectives)
  measured_recall: 0.80-0.87 (2 replicas)
  prior_best_parallel_5_agents: 0.40
  prior_best_single_prompt_checklist: 0.53
  prior_best_2_separate_agents_union: 0.67
architecture_principle: |
  Attention is finite. One agent with a persistent session doing
  taxonomy-scan-then-focused-perspectives outperforms parallel specialists
  because: (1) file context loaded once, (2) later passes aware of earlier
  findings, (3) dedicated turn per category gets full attention.
```

## Companion files

- `TAXONOMY.md` — ~110 abstract bug patterns (append-only). Inlined into turn 1 of unified_harness.
- `BLIND_SPOTS.md` — per-LLM-family empirical misses + cross-family convergence log.
- `HOW_TO_EXTEND.md` — rules for adding to TAXONOMY.md without polluting with instances.
- `VERIFY_GREPS.md` — grep patterns to run as automated gate before/after agent review.
- `REVIEWER_FIXER_CONTRACT.md` — finding lifecycle, who fixes what, by_design handling.
- `runners/codex_cli.sh` — entry point for Codex-hosted author self-review (R1).
- `runners/claude_native.md` — instructions for Claude Code to spawn Agent subagent.
- `runners/cross_family.sh` — R2 orchestrator — picks LLM family different from author.

## Two-round workflow

```yaml
round_1:
  actor: author (whoever wrote the code)
  purpose: catch obvious bugs while context is warm; de-noise round 2
  steps:
    1: author completes implementation
    2: author invokes runner for their host (codex_cli.sh or Claude Task)
    3: unified_harness runs — taxonomy scan + 6 perspectives + merge
    4: findings YAML returned
    5: author fixes each finding (has context — can judge bug vs by_design)
    6: author re-runs unified_harness
    7: loop until zero findings above confidence threshold
    8: author commits with trailer: "Co-Reviewed-By: full-review/round-1"

round_2:
  actor: lead (second LLM) or CI hook
  purpose: find residual subtle bugs author missed due to self-bias
  trigger: commit with Co-Reviewed-By round-1 trailer OR explicit request
  steps:
    1: lead detects author's family (from commit metadata or CLI context)
    2: lead selects CROSS-FAMILY reviewer:
         author=codex   → reviewer=claude + gemini
         author=claude  → reviewer=codex + gemini
         author=gemini  → reviewer=codex + claude
    3: cross-family reviewer runs unified_harness on FIXED code
    4: expected: 0-3 residual findings (most were caught in R1)
    5: if 0 findings → lead marks PR as review-passed
    6: if N findings → lead delegates fixes to author
    7: author fixes in SAME branch, re-runs R1, commits
    8: R2 re-runs on latest commit until 0 residual

never_skip:
  - R1 fix loop — commit without fix loop is not permitted
  - R2 cross-family check on production-critical code (payments, auth, migrations,
    retrieval/ranking, concurrency)
may_skip_R2:
  - documentation-only changes
  - trivial renames
  - test-only additions (if main code untouched)
```

## Core reviewer: `unified_harness`

```yaml
mechanism: single persistent LLM session, 9 sequential turns
turn_1_taxonomy_scan:
  input: files + inline TAXONOMY.md content
  instruction: "apply every pattern to every function/branch; emit findings tagged with taxonomy code"
  output: structured YAML — taxonomy-matched findings only
turn_2_through_7_focused_perspectives:
  categories_in_order:
    - async_concurrency
    - error_handling_silent_failure
    - state_persistence_atomicity
    - validation_security
    - cross_file_consistency_convention_drift
    - budget_governance_observability
  instruction_per_turn: |
    "Focused pass on {category}. You already did taxonomy scan in turn 1
    ({codes_for_category}). Find NEW issues in this category that are context-specific
    and NOT just pattern matches. Do NOT repeat findings from turn 1."
turn_8_final_sweep:
  instruction: "What category did you skip? What cross-cutting concern spans multiple? Add late-caught."
turn_9_merge:
  instruction: "Merge all findings from turns 1-8 into single structured YAML. Deduplicate aggressively. Output ONLY the YAML block."
session_isolation: each run uses a NEW LLM session (not resumed from prior review)
```

Reference implementation: `review_bench/unified_harness_run.py` in this repo.

## Three host entry points

### Entry 1: Claude Code (native, Opus/Sonnet as host)

```yaml
invocation: user types `/full-review <files>` or lead spawns via Agent tool
preferred_tools: [Agent with subagent_type=feature-dev:code-reviewer]
execution: |
  Lead spawns ONE subagent with full unified_harness prompt embedded (taxonomy + 9 turns
  rendered as single multi-step instruction). Subagent operates inside Claude runtime
  using its own tool access. Emits findings YAML. Lead applies fixes (or delegates).
no_external_cli: do NOT call codex/gemini from inside Claude session (quota pollution).
fallback_if_Agent_unavailable: lead does the review itself inside the current Claude session.
see: runners/claude_native.md
```

### Entry 2: Codex CLI author self-review (R1)

```yaml
invocation: bash $SKILL_DIR/runners/codex_cli.sh <fixture_dir_or_file_list>
execution: |
  Shell script drives `codex exec` + `codex exec resume` through 9 turns on a new session.
output: findings.yaml in $CWD
see: runners/codex_cli.sh
```

### Entry 3: Cross-family external reviewer (R2)

```yaml
invocation: bash $SKILL_DIR/runners/cross_family.sh <files> <author_family>
execution: |
  Script picks reviewer family ≠ author_family. Runs unified_harness with chosen
  CLI. Emits findings.
output: findings_r2.yaml + cross_family_diff.md (shows what R2 found that R1 missed)
see: runners/cross_family.sh
```

## Confidence threshold — noise control

```yaml
reviewer_emits_finding_with: confidence_0_to_1
default_threshold: 0.7
lead_visible: findings with confidence >= threshold
full_audit_log: all findings (including below threshold) stored in result dir
tuning:
  production_critical: threshold = 0.6 (more signal, some noise)
  exploratory: threshold = 0.8 (high-precision only)
output_report: findings table sorted by severity then confidence desc
```

## Fixer vs reviewer — who fixes what

```yaml
principle: fixer = author (has context). Reviewer reports, never fixes.
rationale: |
  Reviewer without context risks good-intention wrong fixes — may undo by-design
  features because they look wrong in isolation. Only author can decide bug vs
  by_design. Reviewer's job: surface + explain, not patch.
leader_role:
  - track which R2 findings were resolved by author
  - verify re-review shows zero findings
  - block merge until R2 converges
```

## Meta-learning (self-improvement)

```yaml
after_every_R2_with_findings:
  1: diff reviewer outputs per family:
       - unique_to_A = findings only A raised
       - unique_to_B = findings only B raised
       - convergent = >= 2 families raised
  2: for each unique finding evaluate:
       is_pattern: appears generalizable across projects/files
       is_instance: specific to this commit/session
  3: if is_pattern AND not duplicate of existing taxonomy entry:
       append to TAXONOMY.md per HOW_TO_EXTEND.md schema
  4: if is_instance: skip (do NOT pollute taxonomy)
  5: update BLIND_SPOTS.md:
       append per-family `misses:` entry for any category missed this session
       append to `cross_family_convergent:` if >=2 families hit same finding

never:
  - add instance-level findings to TAXONOMY (use abstract form)
  - duplicate existing pattern (grep TAXONOMY.md before append)
```

## Gate rules (when to block merge)

```yaml
block_merge_if:
  - any S0 finding unresolved
  - any S1 finding unresolved
  - S2 count > 5 unresolved
  - R2 did not run on production-critical change
  - conflict_rate between R1 and R2 > 0.5 (too much disagreement → needs triage)
  - automated_gates (VERIFY_GREPS) found SEC-* match

pass_merge_if:
  - R1 converged (zero findings)
  - R2 converged (zero residual) OR R2 not required by change category
  - automated gates clean
```

## See also

- `review_bench/` in this repo — benchmark harness that validated unified_harness
  vs parallel-agent approaches. Run `python3 review_bench/bench.py --plan configs/matrix_librarian.yaml`
  to reproduce measurements after skill changes.
- `CHANGELOG.md` — development journey, what was tried, what worked.
- [ax-headers](https://github.com/Oldrich333/ax-headers) — complementary skill for code density headers (optional).
