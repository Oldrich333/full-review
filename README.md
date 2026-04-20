<h1 align="center">🔍 full-review</h1>

<p align="center">
  <strong>LLM code review that actually catches bugs — <code>0.80–0.87</code> recall on a 15-bug benchmark,<br>
  vs <code>0.40</code> for the typical "5 parallel reviewers" pattern.</strong>
</p>

<p align="center">
  <a href="#install"><img src="https://img.shields.io/badge/Claude_Code-Skill-8B4789?style=flat-square" alt="Claude Code Skill" /></a>
  <a href="#install"><img src="https://img.shields.io/badge/Codex_CLI-compatible-000?style=flat-square" alt="Codex CLI" /></a>
  <a href="#the-numbers"><img src="https://img.shields.io/badge/recall-0.80--0.87-44cc11?style=flat-square" alt="recall 0.80-0.87" /></a>
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square" alt="License: MIT" /></a>
</p>

---

## TL;DR

A code-review skill that uses **one LLM session doing 9 focused passes** instead
of **N parallel reviewers each doing one shallow pass**. Plus a two-round
workflow (author self-review → cross-family external review) that matches how
good human review actually works.

Dropped into Claude Code or Codex CLI as a plugin skill:

```
/plugin marketplace add Oldrich333/full-review
/plugin install full-review
```

Then type `/full-review` after you've written code.

---

## The numbers

Measured on a real fixture: 15 confirmed S0/S1 bugs from an internal codebase,
2 independent replicas per configuration, semantic similarity scoring (file +
function + token Jaccard against bug aliases).

| Strategy                                | Recall     | Precision | Notes                                   |
|-----------------------------------------|-----------:|----------:|-----------------------------------------|
| Free-form ("please review this code")   | 0.30–0.40  |    ~0.40  | Baseline. What most agents do today.    |
| 5 parallel specialists (v3 approach)    | 0.40       |    ~0.35  | Logic + silent-failure + security + … Wasted tokens, shallow passes. |
| Single-shot **checklist** (taxonomy)    | 0.53       |    ~0.55  | +50 % over free-form just by inlining the taxonomy. |
| 2 agents, union of findings             | 0.67       |    ~0.50  | Diminishing — second agent overlaps.    |
| 🏆 **`unified_harness` (9-turn session)**| **0.80–0.87** | **~0.60** | Same cost as 2 agents; near-human review quality. |

The jump from 0.53 → 0.80+ is the core contribution. It comes from:

1. **One session, not many** — file context is loaded once; later turns see
   earlier findings and don't repeat them.
2. **Taxonomy scan FIRST, then focused perspectives** — turn 1 catches known
   patterns (so turn 2 doesn't waste attention rediscovering them); turns 2–7
   each get a dedicated category with full context.
3. **Final sweep + merge** — turns 8–9 catch what the focused passes skipped
   and produce a deduplicated YAML output.

---

## The journey (what we tried)

The path was not obvious. What follows is honest — v1 through v3 were
worse than expected; v4 worked well almost immediately once we stopped
splitting work between agents that could not see each other.

### v1 — "send 5 specialists in parallel" (recall 0.40)

The intuitive first try: one agent each for logic, silent failures, security,
runtime behaviour, independent reviewer. Aggregate findings. Looks rigorous
on paper.

**What went wrong:** each specialist does a shallow single-shot read. They
overlap on obvious bugs and miss every subtle one. Cost is 5× a single agent.
Recall is 0.40 — worse than one smart prompt.

### v2 — "one monolith prompt with everything" (recall 0.35)

Reaction to v1's waste: squeeze all five specialists into one giant prompt,
call once. **Worse.** Attention gets diffused across categories, model produces
a shallow grab bag.

### v3 — "checklist" (recall 0.53)

Breakthrough: externalise the bug taxonomy into a separate file. Inline it
into the prompt as a checklist the reviewer must apply to every function.
**+50 % recall** from this one change alone. Taxonomy-in-prompt > taxonomy-in-
system-instruction > no-taxonomy.

### v4 — `unified_harness` (recall 0.80–0.87)

What if the checklist pass and the focused perspectives were separate
**turns** in the same session, not merged into one prompt?

```
turn 1:  taxonomy scan (apply every pattern to every function)
turn 2:  async / concurrency pass — find NEW issues, not pattern-matches
turn 3:  error handling / silent failure
turn 4:  state persistence / atomicity
turn 5:  validation / security
turn 6:  cross-file consistency / convention drift
turn 7:  budget / governance / observability
turn 8:  final sweep — what did you skip?
turn 9:  merge — output one deduplicated YAML block
```

One LLM, one persistent session, nine turns. File context loaded once. Each
later turn told "you already did X; find NEW issues in Y." Deduplication
happens at turn 9 when the model sees everything.

This hits 0.80–0.87 recall on the benchmark — roughly what a careful human
reviewer catches — at the cost of ~2 agent-calls. That is the shipping
configuration.

### Two-round workflow

On top of `unified_harness` the skill ships a two-round pattern:

- **Round 1** — *author* runs `unified_harness` against their own fresh code.
  Cheap, fast, catches ~80 % of what will be caught total. Fixes applied
  immediately while context is warm.
- **Round 2** — a **different LLM family** reviews the fixed code. (Codex → Claude + Gemini, Claude → Codex + Gemini, etc.) Expected residual is 0–3 findings, most are genuine
  blind spots of family 1.

`BLIND_SPOTS.md` documents empirically observed per-family misses so you can
tune which combinations make sense for your code.

### What we did NOT build (and why)

- **Auto-fixer.** Reviewer and fixer are separate roles on purpose. Reviewer
  without context makes good-intention wrong fixes (undoes by-design logic
  because it looks wrong in isolation). Only the author can judge bug vs
  by-design. See [`REVIEWER_FIXER_CONTRACT.md`](skills/full-review/REVIEWER_FIXER_CONTRACT.md).
- **Fine-tuned classifier.** A general LLM with a good prompt + a taxonomy
  outperformed any classifier we tried. The taxonomy is the moat, not the
  model weights.
- **IDE integration.** `/full-review` on the CLI is enough. IDE hooks are
  lipstick.

---

## Install

### Claude Code

```
/plugin marketplace add Oldrich333/full-review
/plugin install full-review
```

Then `/full-review <paths>` in any repo.

### Codex CLI

```bash
git clone https://github.com/Oldrich333/full-review ~/.codex/skills/full-review
# Tell codex to see the skill dir (check your codex settings)
```

Then invoke `/full-review` from a Codex session.

### Bare bench harness (no skill)

If you just want to run the benchmark tooling on your own fixtures:

```bash
git clone https://github.com/Oldrich333/full-review
cd full-review/review_bench
export CODEX_CLI_WRAPPER=/path/to/your/codex/wrapper.sh  # see review_bench/README.md
python3 unified_harness_run.py --fixture my_fixture --run-id demo --replica r1
python3 score.py --findings results/.../findings.yaml --manifest fixtures/my_fixture/manifest.yaml
```

---

## Repository layout

```
skills/full-review/
  SKILL.md                      entry point (Claude/Codex plugin)
  TAXONOMY.md                   ~110 abstract bug patterns, inlined at turn 1
  BLIND_SPOTS.md                per-LLM-family empirical misses
  HOW_TO_EXTEND.md              rules for adding to the taxonomy safely
  VERIFY_GREPS.md               grep patterns for automated pre/post gates
  REVIEWER_FIXER_CONTRACT.md    finding lifecycle + who fixes what
  CHANGELOG.md                  what changed, when, why
  runners/
    codex_cli.sh                R1 self-review runner for Codex authors
    claude_native.md            Claude Code Agent-tool invocation pattern
    cross_family.sh             R2 external-review orchestrator

review_bench/
  bench.py                      plan + batch runner
  unified_harness_run.py        9-turn harness (the winning config)
  run_reviewer.py               single-shot checklist / free-form runner
  score.py                      semantic scoring vs manifest
  lib/                          adapters, prompts, normalize, score helpers
  configs/                      reviewer matrix configs (edit to your needs)
  fixtures/
    README.md                   fixture format spec (build your own)

plugins/full-review/            (thin wrapper for Claude Code plugin loader)
```

---

## Extending the taxonomy

The taxonomy is the high-leverage knob. Rules in
[`HOW_TO_EXTEND.md`](skills/full-review/HOW_TO_EXTEND.md):

- **Patterns, not instances.** "`not column_expr` in SQLAlchemy WHERE (always
  False/True in Python)" ✅. "The bug in commit abc123" ❌.
- **Detectable.** Grep, AST, or clear prompt pattern.
- **Deduplicated.** Merge paraphrases into `aliases:` on one entry, don't
  create parallel entries.

Every R2 run emits a meta-learning block listing candidate new patterns. Review
them, keep the generalisable ones, discard the instance-level noise.

---

## Companion skill: `ax-headers`

Related but separate skill for code-density headers (single-line shard
headers on every `.py` that encode the file's role and version in
machine-readable form). See [ax-headers](https://github.com/Oldrich333/ax-headers)
if interested — `full-review` does not require it.

---

## License

MIT. Use freely, attribution appreciated.

If you use this at a company and find it useful, file an issue with the
benchmark numbers you get on your own fixtures — helps calibrate the
taxonomy.
