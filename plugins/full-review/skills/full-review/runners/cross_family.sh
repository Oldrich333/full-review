#!/usr/bin/env bash
# cross_family.sh — R2 external review runner
#
# Usage:
#   bash cross_family.sh <fixture_dir_or_file_list> <author_family> [--output-dir DIR]
#
# author_family ∈ {codex, sonnet, opus, gemini}
# Picks 1-2 reviewer families DIFFERENT from author. Runs unified_harness on each.
# Emits findings_r2.yaml (union) and cross_family_diff.md (per-family unique vs convergent).

set -euo pipefail

if [[ $# -lt 2 ]]; then
    echo "Usage: $0 <files_or_dir> <author_family> [--output-dir DIR]" >&2
    echo "  author_family: codex | sonnet | opus | gemini" >&2
    exit 1
fi

TARGET="$1"
AUTHOR_FAMILY="$2"
shift 2
OUTPUT_DIR="${OUTPUT_DIR:-./full_review_r2_$(date +%Y%m%d_%H%M%S)}"
while [[ $# -gt 0 ]]; do
    case "$1" in
        --output-dir) OUTPUT_DIR="$2"; shift 2 ;;
        *) echo "Unknown arg: $1" >&2; exit 1 ;;
    esac
done

mkdir -p "$OUTPUT_DIR"

# Select reviewer families ≠ author
case "$AUTHOR_FAMILY" in
    codex)          REVIEWERS=("sonnet" "gemini_flash") ;;
    sonnet|opus)    REVIEWERS=("codex_high" "gemini_flash") ;;
    gemini)         REVIEWERS=("codex_high" "sonnet") ;;
    *)              echo "ERROR: unknown author_family $AUTHOR_FAMILY" >&2; exit 1 ;;
esac

echo "=== R2 cross-family review ==="
echo "Author family: $AUTHOR_FAMILY"
echo "Reviewer families: ${REVIEWERS[*]}"
echo ""

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REVIEW_BENCH="${REVIEW_BENCH:-$SCRIPT_DIR/../../../review_bench}"

# Stage fixture
if [[ -d "$TARGET" ]]; then
    FIXTURE_DIR="$TARGET"
    FIXTURE_NAME="$(basename "$TARGET")"
else
    FIXTURE_NAME="adhoc_r2_$(date +%s)"
    FIXTURE_DIR="$REVIEW_BENCH/fixtures/$FIXTURE_NAME"
    mkdir -p "$FIXTURE_DIR"
    # TARGET may be a newline-separated list of file paths (preserves spaces in names)
    while IFS= read -r f; do
        [[ -n "$f" && -f "$f" ]] && cp "$f" "$FIXTURE_DIR/"
    done <<< "$TARGET"
fi

# NOTE: unified_harness_run.py currently only implements codex_high.
# For sonnet/gemini reviewer families, we fall back to single-shot checklist
# via run_reviewer.py (+30-40% recall gap vs unified_harness, but workable).
# TODO: port unified_harness to Claude native (Task tool) and Gemini (CLI loop).

cd "$REVIEW_BENCH"
RUN_ID="r2_$(date +%Y%m%d_%H%M%S)"

for R in "${REVIEWERS[@]}"; do
    echo "=== reviewer: $R ==="
    case "$R" in
        codex_high)
            python3 unified_harness_run.py \
                --fixture "$FIXTURE_NAME" \
                --run-id "$RUN_ID" \
                --replica "r_${R}"
            SRC="results/$RUN_ID/$FIXTURE_NAME/codex_high__unified_harness/r_${R}/findings.yaml"
            ;;
        sonnet)
            python3 run_reviewer.py \
                --fixture "$FIXTURE_NAME" \
                --strategy checklist \
                --model claude_sonnet \
                --run-id "$RUN_ID" \
                --replica "r_${R}"
            SRC="results/$RUN_ID/$FIXTURE_NAME/claude_sonnet__checklist/r_${R}/findings.yaml"
            ;;
        gemini_flash)
            python3 run_reviewer.py \
                --fixture "$FIXTURE_NAME" \
                --strategy checklist \
                --model gemini_flash \
                --run-id "$RUN_ID" \
                --replica "r_${R}"
            SRC="results/$RUN_ID/$FIXTURE_NAME/gemini_flash__checklist/r_${R}/findings.yaml"
            ;;
    esac
    if [[ -f "$SRC" ]]; then
        cp "$SRC" "$OUTPUT_DIR/findings_${R}.yaml"
    fi
done

# Union + diff report — paths passed via env, NOT interpolated into code string
# (F-005 fix: unquoted heredoc + user-controlled paths = code injection surface)
CF_REVIEWERS="$(IFS=,; echo "${REVIEWERS[*]}")" \
CF_OUTPUT_DIR="$OUTPUT_DIR" \
CF_REVIEW_BENCH="$REVIEW_BENCH" \
CF_AUTHOR_FAMILY="$AUTHOR_FAMILY" \
python3 - <<'PYEOF' > "$OUTPUT_DIR/cross_family_diff.md"
import os, sys, yaml
from pathlib import Path

REVIEW_BENCH = os.environ["CF_REVIEW_BENCH"]
OUTPUT_DIR = os.environ["CF_OUTPUT_DIR"]
AUTHOR_FAMILY = os.environ["CF_AUTHOR_FAMILY"]
REVIEWERS = [r for r in os.environ["CF_REVIEWERS"].split(",") if r]

sys.path.insert(0, REVIEW_BENCH)
from lib.union import union_findings

families = {}
for r in REVIEWERS:
    path = Path(OUTPUT_DIR) / f"findings_{r}.yaml"
    if path.exists():
        families[r] = (yaml.safe_load(path.read_text()) or {}).get("findings", [])

listings = list(families.values())
unioned, _ = union_findings(listings) if listings else ([], [])

print(f"# Cross-family R2 report")
print(f"Author family: {AUTHOR_FAMILY}")
print(f"Reviewer families: {list(families.keys())}")
print(f"Total findings (unioned): {len(unioned)}")
print()
for fam, finds in families.items():
    print(f"## {fam}: {len(finds)} findings")
    for f in finds[:15]:
        print(f"  - [{f.get('severity','?')}] {f.get('symptom','')[:100]}")
print()
print("## Unioned (deduplicated)")
for f in unioned[:30]:
    sources = f.get("_source_replicas", [])
    sym = f.get("symptom", "")[:100]
    sev = f.get("severity", "?")
    print(f"  - [{sev}] ({len(sources)} reviewers) {sym}")
PYEOF

# Union findings.yaml for author to consume
CF_REVIEWERS="$(IFS=,; echo "${REVIEWERS[*]}")" \
CF_OUTPUT_DIR="$OUTPUT_DIR" \
CF_REVIEW_BENCH="$REVIEW_BENCH" \
python3 - <<'PYEOF'
import os, sys, yaml
from pathlib import Path

REVIEW_BENCH = os.environ["CF_REVIEW_BENCH"]
OUTPUT_DIR = os.environ["CF_OUTPUT_DIR"]
REVIEWERS = [r for r in os.environ["CF_REVIEWERS"].split(",") if r]

sys.path.insert(0, REVIEW_BENCH)
from lib.union import union_findings

all_findings = []
for r in REVIEWERS:
    path = Path(OUTPUT_DIR) / f"findings_{r}.yaml"
    if path.exists():
        all_findings.append((yaml.safe_load(path.read_text()) or {}).get("findings", []))

unioned, _ = union_findings(all_findings) if all_findings else ([], [])
with (Path(OUTPUT_DIR) / "findings_r2.yaml").open("w") as out:
    yaml.safe_dump({"findings": unioned}, out, sort_keys=False)
PYEOF

echo ""
echo "=== R2 cross-family review complete ==="
echo "Report: $OUTPUT_DIR/cross_family_diff.md"
echo "Union findings: $OUTPUT_DIR/findings_r2.yaml"
echo ""
echo "Next:"
echo "  1. Lead reviews cross_family_diff.md"
echo "  2. Delegate fixes to author (author has context)"
echo "  3. Author commits fixes, re-runs R1 → R2"
echo "  4. R2 re-runs until zero residual"
