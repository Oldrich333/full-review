# How to extend TAXONOMY.md without polluting it

```yaml
principle: TAXONOMY is abstract reusable patterns, NOT a changelog of past bugs
goal: stay under 100 high-quality patterns vs 500 noisy ones
measurement: a good pattern fires on code it has never seen; a bad one references specific files or commits
```

## Schema (every entry MUST follow)

```yaml
CATEGORY-NNN:
  name: snake_case_pattern_name
  severity: S0 | S1 | S2
  blast: DATA | SERVICE | SYSTEM | SECURITY | CONFIG | ARCHITECTURE | COST | OBSERVABILITY
  detect: |
    Concrete pattern that a grep, AST walk, or LLM scan can match.
    Describe code shape, not an incident.
    Example (good): "f-string or .format() inside SQL string passed to execute()"
    Example (bad): "line 342 in payments.py uses f-string SQL"
  fix: |
    Pattern-level remediation. What to CHANGE in the code shape.
    Example (good): "parameterize query with %s placeholders + params tuple"
    Example (bad): "replace the f-string on line 342 with %s"
  aliases:
    - paraphrase for semantic matching (helps reviewer identify same bug in different words)
    - another paraphrase
  discovered_by: llm_family_YYYY-MM-DD
  note: |
    Optional. One short line on WHY a particular LLM family caught it and another missed it.
    Feeds the cross-family meta-learning.
```

## Categories (pick one; create new only after 3+ entries would fit)

```
AC   async/concurrency
EH   error handling / silent failure
PR   process / subprocess
ST   state / persistence / atomicity
VS   validation / security
CF   config / schema
BU   budget / cost
RT   retry / HTTP
OB   observability
LC   lifecycle / status transitions
PD   polymorphism / dispatch
GV   governance / guard
ARC  architecture / cross-file drift
SEC  security-specific (when VS is too generic)
```

## Rules — what belongs in TAXONOMY

**YES — add to TAXONOMY:**
- Pattern generalizable across multiple projects
- Detectable by grep or structured LLM scan
- Has a clear fix at the pattern level
- Named without reference to specific commits/files/dates
- Not a duplicate of existing entry (check aliases first)

**NO — do NOT add to TAXONOMY:**
- Specific instance: "bug in PKT-5 commit 51d20e0"
- Concrete location: "compressor_tick.py line 234 missing wrapper"
- Dated incident: "LLM provider down 2026-04-18"
- Pattern with no detect/fix shape — just a war story
- Duplicate of existing entry (merge into that entry's aliases instead)
- Entries where `discovered_by` is the only distinguishing field

## Deduplication protocol before appending

```bash
# 1. grep for same name
grep -i "$NEW_NAME" TAXONOMY.md

# 2. grep for same symptom keywords
grep -i "$KEY_TERM_FROM_DETECT" TAXONOMY.md

# 3. if similar entry exists:
#    - add YOUR new paraphrase to its aliases field
#    - update its `note:` with the new discovered_by date
#    - DO NOT create a parallel entry

# 4. only create new entry if pattern is genuinely distinct
```

## Red flags that an entry is a disguised instance

- `detect:` references a file path, class name, or commit SHA
- `note:` spans more than 3 lines or is a narrative
- name contains numbers like `_pkt5` or `_session_3` or `_n4`
- severity is justified by "this specific incident caused X" rather than "this class of bug causes X"

If you see any of these, move to CHANGELOG.md (see below) and rewrite the TAXONOMY entry abstractly.

## CHANGELOG vs TAXONOMY

```yaml
CHANGELOG.md:
  scope: narrative history — what was found, when, in which session, why it mattered
  entries: free-form prose with commit refs, session IDs, before/after
  purpose: institutional memory, debugging "why is this code the way it is"

TAXONOMY.md:
  scope: abstract patterns — code shape + fix, nothing else
  entries: strict schema, no dates in detect/fix, no prose filler
  purpose: active reviewer prompt material — what to scan for
```

When in doubt, write CHANGELOG first. Then extract the abstract pattern to TAXONOMY if the pattern is genuinely new and generalizable.

## Promotion discipline — who merges TAXONOMY changes

```yaml
author_of_change:
  - reviewer agent that found the bug (attribution in discovered_by)
  - OR human reviewer after analysis
merge_gate:
  - must pass dedup protocol (grep first)
  - must match schema
  - appends go to END of category section
  - git commit: "taxonomy: add {CATEGORY}-{NNN} {pattern_name} — {family}"
```

## Quarterly prune (prevention of rot)

Every quarter (or when TAXONOMY exceeds ~100 entries):
1. Grep TAXONOMY for entries NOT cited in any review finding for 90+ days
2. For each stale entry:
   - ask: is this pattern still real, just not triggered? → keep
   - ask: was this pattern subsumed by a more abstract one? → merge into the abstract one
   - ask: is this an instance disguised as pattern? → move to CHANGELOG
3. Commit: "taxonomy: prune stale entries — {count} merged / {count} moved to changelog"

Rot prevention: a taxonomy that only grows becomes an unread encyclopedia.
