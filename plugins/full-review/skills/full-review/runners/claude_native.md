# Running /full-review from Claude Code (native host)

## When to use this runner

- You're Claude Code (Opus/Sonnet) as orchestrator or lead
- You want to review files in current or adjacent repo
- You want to stay inside Claude runtime (native subagents, no external CLI)

## Invocation patterns

### Pattern 1: Lead invokes via Agent tool (R2 typical)

```python
# From orchestrator (Claude Code Opus as lead)
Agent(
    description="Cross-family R2 review",
    subagent_type="feature-dev:code-reviewer",
    prompt="""
You are doing R2 cross-family review. Author finished R1 self-review.
Files to review (absolute paths):
  - /abs/path/to/module_a.py
  - /abs/path/to/module_b.py

Run unified_harness style — 9 sequential passes in your own reasoning:

TURN 1 — TAXONOMY SCAN:
[inline the TAXONOMY.md contents here, ~80 patterns]
Apply every pattern to every function. Emit findings tagged with code.

TURN 2 — async/concurrency focused pass:
You already did pattern scan in turn 1. Find NEW async/concurrency issues
specific to this code context, not covered by patterns.

TURN 3 — error handling / silent failure focused pass:
Same principle, new category.

TURN 4 — state persistence / atomicity
TURN 5 — validation / security
TURN 6 — cross-file consistency / convention drift
TURN 7 — budget / governance / observability

TURN 8 — final sweep: what category did you skip? what cross-cutting concerns?

TURN 9 — merge all findings into one YAML block, deduplicate, emit.

Output: structured YAML following contract in `review_bench/lib/prompts.py::OUTPUT_CONTRACT` (see repo).
""".strip()
)
```

### Pattern 2: Author self-review inside Claude session (R1 rare — if author IS Claude)

```python
# From author (Claude coder finishing work)
# Use same prompt as Pattern 1 but emphasize: you're reviewing YOUR OWN code,
# you have context, you will be the fixer.

# After receiving findings:
#   For each finding above confidence 0.7:
#     1. Decide bug vs by_design (you have context)
#     2. If bug: apply fix (Edit/Write)
#     3. If by_design: add to .hive_ignore with justification
#   Re-run review until zero findings above threshold.
```

## Why Task tool not separate CLI

- Claude session has finite context + quota — external CLI in same process wastes both
- Subagent via Agent tool runs in isolated context (doesn't clutter main)
- Findings returned as structured YAML — easy to parse
- Subagent can read files with absolute paths (Claude tool access)

## Anti-patterns

- Don't invoke Codex CLI or Gemini CLI from inside the Claude session — use them only when the foreign runtime is the host (i.e., `cross_family.sh` running outside Claude)
- Don't spawn 5 parallel reviewers — one unified_harness agent matches recall at 20 % the cost
- Don't embed whole CLAUDE.md or prior commits in the prompt — only the files under review + the TAXONOMY

## Taxonomy injection — how to include TAXONOMY.md

```python
taxonomy_text = Read("~/.claude/skills/full-review/TAXONOMY.md")
prompt = f"""
{instructions_preamble}

TAXONOMY:
{taxonomy_text}

FILES TO REVIEW:
{files_block}

{output_contract}
"""
```

TAXONOMY.md should be ≤ 15 KB text to stay efficient. If it grows larger, split by category and inject only relevant sections based on diff content.
