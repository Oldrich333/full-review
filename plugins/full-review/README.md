# full-review plugin

Claude Code / Codex CLI plugin packaging of the `full-review` skill.

See the [repository README](../../README.md) for the full story, benchmark
numbers, and install instructions.

## What this plugin provides

- `/full-review` — runs unified_harness (9-turn code review) on the current
  diff or explicit file list
- Trigger phrases: `review the code`, `run full review`, `code review`
- Skill content: ~110-pattern taxonomy + per-family blind-spot log + two-round
  workflow (R1 author self-review, R2 cross-family external review)

## Install

```
/plugin marketplace add Oldrich333/full-review
/plugin install full-review
```

## Files

- `.claude-plugin/plugin.json` — plugin metadata
- `skills/full-review/` — the actual skill content loaded at runtime
