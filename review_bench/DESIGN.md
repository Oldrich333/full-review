# Review-Quality Benchmark & Service — Design

Status: draft v0.1 (2026-04-20)
Council: Codex 5.4 high (complete); Gemini 3 Pro (pending — retry if needed)
Source: /tmp/bench_council_prompt.md + CLAUDE.md rule 10/11 + session depth-first observation

## Problem statement

1. **Depth-first blind spot.** A single LLM reviewer latches onto a few findings and misses the rest. Empirical: packet-2 round-1 caught 14 bugs; round-2 of same severity found 8 more the first reviewer missed entirely.
2. **Finder ≠ fixer.** Reviewer flags → different agent fixes without context → regressions or "fix" of by-design behavior.

Benchmark goal: measurably compare **models × prompt strategies × reviewer-fixer contracts** on known-buggy fixtures; track cost-per-bug-caught; eventually spin out as standalone service.

## Ground-truth strategy (Codex: "seed, not truth")

- Fix commits = **candidate list**, not truth. Human curator must verify each.
- Each bug in manifest has: `id | severity | file | line_range | symptom | invariant_violated | evidence | aliases` — aliases for semantic dedup (caller vs callee, paraphrases).
- Scoring = **semantic match, not line-exact**. Valid finding at caller counts if invariant matches.
- Include bugs with root cause **outside** the changed-lines window (commit-diff is a hint, not a fence).
- Store `candidate_bugs` (unverified, from old agent runs) separately from `confirmed_bugs`.
- Keep a **hidden holdout fixture set** — fixtures never shown during prompt tuning. Prevents specialist overfit.

## Prompt-strategy taxonomy (expanded per Codex)

Initial 6 + 6 Codex additions = **12 strategies**:

| # | Name | Essence |
|---|------|---------|
| 1 | free_form | Baseline "find bugs". |
| 2 | forced_enumeration | Table row per function/branch, explicit y/n. |
| 3 | checklist | Scan against SFH/DOM taxonomy line-by-line. |
| 4 | chunked_reread | N-line windows, review each independently, union. |
| 5 | multi_agent_consensus | 3 cheap reviewers, union findings, disagreement = signal. |
| 6 | reviewer_fixer | Inline patch + justification per finding. |
| 7 | invariant_first | Infer intended invariants, check every path. |
| 8 | runtime_path_trace | For each changed hunk: callers, state change, silent failures. |
| 9 | negative_space | What's **missing** — await, error handling, idempotency, logging. |
| 10 | two_pass | Pass 1 enumerate (no judgement), pass 2 deduplicate+classify. |
| 11 | adversarial_patch | Assume fix is wrong/incomplete, construct counterexamples. |
| 12 | oracle_assisted | Run static checks / targeted tests first, then explain failures. |

MVP: score subset (1, 2, 9, 10) first — cheapest to implement and most distinct.

## Reviewer-fixer contract (per Codex)

```yaml
finding:
  id: F-001
  severity: S0|S1|S2
  confidence: 0.0-1.0
  file: path
  line_range: [start, end]
  symptom: short observable effect
  invariant_violated: contract statement
  evidence: concrete trace / counterexample
  patch_intent: minimal description (not code yet)

# leader decision per finding_id:
decision: accept_bug | by_design | needs_more_evidence | defer

# patch batch — only after decisions:
patch:
  finding_ids: [F-001, F-003]
  diff: unified-diff
  tests_run: [test names]
  residual_risks: text
  not_patched:
    - id: F-002
      reason: by_design
      justification: text
```

Invariants enforced by harness:
- Every patch hunk maps to a `finding_id` (no opportunistic refactors).
- Reviewer may only patch `accept_bug`. `needs_more_evidence` triggers evidence round.
- "Design objection" channel: reviewer can flag `looks_by_design_but_risky` for leader attention without scoring impact.

Anticipated failure modes (track as meta-findings):
- Overfitting patch to own mistaken finding.
- Silent behavior change.
- Symptom-only fix missing the invariant.
- Unreported by-design drops.
- Underreporting uncertain cases to look precise.

## Scoring — judge rubric (Codex: "rubric first, judge second")

Finding status (judged against manifest item only, judge never sees commit SHA or full manifest):
- `matches_known_bug` → count toward recall
- `duplicate` → collapse
- `plausible_new_bug` → human queue
- `false_positive` → hurts precision
- `by_design` → neutral (confirmed by manifest note)
- `insufficient_evidence` → doesn't count either way

Evidence threshold: finding must name invariant/failure mode concretely enough that a fixer could act. Vague "maybe async issue here" ≠ caught.

Severity normalization: reviewer-reported severity ignored; judge re-labels per manifest. Prevents S0 inflation.

## Metrics

- recall, precision, severity_weighted_recall (S0=3, S1=2, S2=1)
- tokens_in / tokens_out / wall_clock / retries
- cost_per_bug_caught (primary rank key)
- run N=3 replicas per (fixture × config) → mean + variance + worst-case

## Service architecture — MVP

Per Codex: CLI first, GitHub Action next, defer daemon.

```
scripts/review_bench/
├── DESIGN.md                          this file
├── fixtures/
│   ├── pkt_async_51d20e0/
│   │   ├── *.py                       buggy parent state
│   │   └── manifest.yaml              confirmed bugs
│   ├── librarian_ce7e89d/
│   └── dlq_urgency_067ec69/
├── holdout/                           hidden, not used in tuning
├── configs/
│   ├── sonnet_free_form.yaml
│   ├── sonnet_forced_enum.yaml
│   ├── codex_high_negative_space.yaml
│   ├── gemini_flash_two_pass.yaml
│   └── ...
├── lib/
│   ├── diff_slicer.py
│   ├── context_packer.py
│   ├── model_adapter.py               unified shim: sonnet/opus/gemini/codex
│   ├── finding_normalizer.py
│   ├── judge.py                       rubric + strong-judge fallback
│   ├── cost_tracker.py
│   └── result_store.py                immutable per-run dir
├── run_reviewer.py                    one config × one fixture × 1 replica
├── score.py                           findings vs manifest → metrics
├── bench.py                           orchestrator: matrix + replicas
└── results/
    └── 2026-04-20_<run_id>/
        ├── raw/                       per-replica stdin+stdout+tokens
        ├── findings_normalized.json
        ├── judge_decisions.json
        └── report.md
```

## Measurement pitfalls — explicit mitigations

| Pitfall | Mitigation |
|---------|------------|
| Training leakage on public commits | Include private/unreleased fixtures too |
| Overfit on 3 fixtures | Hidden holdout, never shown during tuning |
| Line-match bias | Semantic dedup via aliases |
| Duplicate inflation | Finding normalizer collapses before scoring |
| Articulate-but-wrong | Evidence threshold; judge rejects vague |
| Cost distortion | Include retries + judge + patch cost |
| Severity gaming | Judge re-labels per manifest |
| Tool asymmetry | Same context envelope per config |
| Non-determinism | N=3 replicas, report variance |
| Prompt leakage | Strip file paths named after fix? No — keep real; strip commit SHA from context |

## Phasing

- **Phase 1 (now, ~4h):** 3 fixtures curated → harness scaffold → 4 configs × 3 fixtures × 3 replicas = 36 runs → first report.
- **Phase 2:** Expand to all 12 strategies on 2 fixtures. Hidden holdout fixture added.
- **Phase 3:** Reviewer-fixer contract integrated; judge + leader loop end-to-end.
- **Phase 4:** Decide CLI vs GH Action spin-out. Only if scoring loop is trustworthy (Codex: hard warning).

## Gemini Flash additions (Pro timed out; Flash fallback 2026-04-20)

- **Synthetic mutants as holdout**: inject removed `await`, swapped comparison,
  missed lock — regressions not in any commit. Prevents training leakage and
  extends ground truth cheaply.
- **Silver-standard ground truth**: union findings from Council of Three
  (Opus, Gemini Pro, Codex high), human-verify only disagreements. Complements
  fix-commit curation.
- **Two more prompt strategies to add** (→ 14 total):
  - `13. speculative_trace` — trace a specific malformed input through the logic
    before identifying bugs. Surfaces runtime-reachable defects.
  - `14. contrastive_review` — provide buggy file + unrelated "good" reference
    file from same project to anchor local style and safety patterns.
- **.hive_ignore suppress-list**: by-design rejections hashed (file + line
  context + finding type) and stored project-local to prevent re-reporting
  across refactors. Solves the "same by-design finding re-emerges every review" pain.
- **Execution-grounded judge**: if the reviewer claims a bug, judge's primary
  task is to emit a minimal reproduction script. If the script passes on the
  buggy code, the finding is a false positive. Most robust precision measure.
- **Patch-overlap failure mode**: two fixes in the same file conflict;
  fixer must apply sequentially and re-validate AST after each patch.
- **Context-fragmentation pitfall**: action-at-distance bugs (return-type
  change in api.py breaking client.py) require multi-file context packing,
  not just diff. Already covered but now explicit.
- **Verbosity bias in judge**: judges prefer longer, confident-sounding
  reports even if wrong. Use strict line-level precision + evidence threshold.

## Open questions (founder)

- Size of holdout set — enough to matter, small enough we don't waste bugs.
- Private-fixture source — internal Hive bugs from KG artifacts?
- Judge model choice for v1 — Sonnet (cheap) or Opus (consistent)?
- Reviewer-fixer: single-shot vs two-phase (findings → decisions → patch)?
