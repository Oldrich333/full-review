# review_bench — benchmark harness for LLM code reviewers

This harness quantifies how well different LLM review strategies catch real bugs.
It is the tool that validated `unified_harness` (0.80–0.87 recall) vs
parallel-specialist approaches (0.40 recall baseline).

## What it does

Given a **fixture** (directory of buggy Python + `manifest.yaml` listing
confirmed bugs), runs one or more reviewer configurations against it and
scores findings against ground truth. Outputs recall, precision, severity-
weighted recall, per-bug status (caught / missed).

## Quick start

```bash
# 1. Build or obtain a fixture (see fixtures/README.md for format)
# 2. Run a single reviewer
python3 run_reviewer.py \
    --fixture my_fixture \
    --strategy checklist \
    --model codex_high \
    --run-id demo \
    --replica r1

# 3. Run the unified_harness (9-turn codex session)
python3 unified_harness_run.py \
    --fixture my_fixture \
    --run-id demo \
    --replica r1

# 4. Score against manifest
python3 score.py \
    --findings results/demo/my_fixture/codex_high__unified_harness/r1/findings.yaml \
    --manifest fixtures/my_fixture/manifest.yaml
```

## Environment configuration

Codex and Gemini are invoked via shell wrappers you provide. Set these env
vars to point at your own wrappers:

```bash
export CODEX_CLI_WRAPPER=/path/to/ask-codex.sh    # accepts --high|--medium|--spark
export GEMINI_CLI_WRAPPER=/path/to/ask-gemini.sh  # accepts --flash|--pro
```

Minimal wrapper example (`ask-codex.sh`):

```bash
#!/usr/bin/env bash
tier=$1
case "$tier" in
    --high)   effort=high ;;
    --medium) effort=medium ;;
    --spark)  effort=minimal ;;
esac
exec codex exec --model gpt-5.4 -c "effort=$effort" -s danger-full-access --skip-git-repo-check -
```

For containerized codex (e.g., inside Docker), set:

```bash
export CODEX_CONTAINER=my-container        # runs codex via docker exec
export CODEX_CONTAINER_PATH=/opt/node/bin  # PATH prefix inside container
export CODEX_WORKDIR=/data/work            # cd target
export CODEX_MODEL=gpt-5.4                 # override model id
```

## Reviewer strategies

- `free_form` — single LLM call, no taxonomy hint. Baseline. ~0.30–0.40 recall.
- `checklist` — single LLM call with TAXONOMY.md inlined as checklist. ~0.50–0.55 recall.
- `unified_harness` — 9-turn persistent session, taxonomy scan + 6 perspectives + sweep + merge. **0.80–0.87 recall** (measured on librarian fixture, 15 S0/S1 bugs, 2 replicas).

## Model adapters

Defined in `lib/adapters.py`:

- `codex_high`, `codex_medium`, `codex_spark` — via `$CODEX_CLI_WRAPPER`
- `gemini_flash`, `gemini_pro` — via `$GEMINI_CLI_WRAPPER`
- `claude_sonnet`, `claude_opus` — via the `claude` CLI in `--print` mode

Add more by extending `ADAPTERS` at the bottom of `adapters.py`.

## Output layout

```
results/<run_id>/<fixture>/<model>__<strategy>/<replica>/
  findings.yaml         # normalized findings list
  metadata.json         # turn timings, session ids, exit codes
  turn_01.txt ...       # raw LLM outputs per turn (unified_harness only)
  score.json            # after running score.py
```

## Key findings

1. **Checklist beats free-form by ~50%.** Inlining a bug taxonomy into the
   prompt is the single highest-leverage change.
2. **Persistent session beats parallel specialists.** 5 parallel single-shot
   reviewers yielded 0.40 recall; one 9-turn session yielded 0.80+.
3. **Cross-family union beats single-family replication.** Codex + Sonnet +
   Gemini find different blind spots; union recall > any single family
   with more replicas.
4. **Replication produces diminishing returns.** r1 and r2 of the same
   config converge within 5 % — investing a 3rd replica of the same config
   is worse than running a 2nd config.
