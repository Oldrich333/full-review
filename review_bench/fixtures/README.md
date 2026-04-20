# Benchmark Fixtures

A fixture is a directory of Python source files + a `manifest.yaml` listing
**confirmed bugs** that a correct review would surface. The bench harness
scores reviewer outputs against this ground truth.

This repository ships the tooling but not the original proprietary fixtures
used to validate `unified_harness` (0.80–0.87 recall). The format is fully
documented below so you can build your own from any real buggy codebase you
have access to (fixed vs parent-buggy commits work well).

## Fixture layout

```
fixtures/
  my_fixture_name/
    manifest.yaml           # ground truth (see format below)
    module_a.py             # buggy source
    module_b.py
    ...
```

## manifest.yaml format

```yaml
fixture_id: my_fixture_name
source_commit: <git-sha>
source_commit_type: "fix (parent = buggy state)"  # or "buggy"
severity_profile:
  S0: 4
  S1: 11
  S2: 0
context_note: |
  Short description of where these bugs were observed and how they were
  confirmed (e.g., external review session, production incident, etc.).

confirmed_bugs:

  - id: my-fixture-001
    severity: S0                     # S0 | S1 | S2
    file: module_a.py
    function: _persist_curated_result
    symptom: One-line summary of what goes wrong at runtime.
    invariant_violated: |
      The rule that the buggy code breaks, stated positively.
    evidence: |
      Concrete reasoning chain (how the failure is triggered, what state
      leads to it, why existing guards do not catch it).
    aliases:
      - "alternate phrasing of same bug #1"
      - "second alternate phrasing (used for matching)"
    fix_summary: One-line description of the actual fix applied in the source_commit.
```

## How scoring uses this

`score.py` matches each reviewer finding against every `confirmed_bug` using a
weighted similarity: file match (0.15) + function name hit (0.15) + line
overlap (0.08–0.20) + meaningful-token Jaccard on
symptom+invariant+evidence+aliases (up to 0.50). Threshold 0.40 to claim a
match. See `lib/score.py` for details.

The `aliases` list is the single most important field for scoring quality —
one phrasing rarely covers how different reviewer styles describe the same
bug. Aim for 2–4 alternate phrasings per bug.

## How to build a fixture from your codebase

1. Pick a commit that fixed real bugs (`git log --grep="fix:"` or similar).
2. Check out the **parent** of that commit (the buggy state).
3. Copy the touched files into `fixtures/<your-name>/`.
4. Read the fix commit + review history, distill each distinct bug into a
   `confirmed_bug` entry. Real bugs = multiple S0/S1 per fix commit.
5. Run a baseline reviewer on the fixture and verify it misses ≥1 known bug —
   otherwise the fixture is too easy to be useful.

## Minimum viable fixture

A fixture with 3–5 confirmed bugs across 2–3 files is enough to differentiate
reviewer strategies. Smaller fixtures are noisier; larger ones (10+ bugs) are
where `unified_harness` pulls clearly ahead of single-shot checklists.
