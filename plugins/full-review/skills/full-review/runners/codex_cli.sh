#!/usr/bin/env bash
# codex_cli.sh — R1 self-review runner for Codex authors
#
# Usage:
#   bash codex_cli.sh <fixture_dir_or_file_list> [--output-dir DIR]
#
# Author (Codex CLI) invokes this after completing implementation.
# Runs unified_harness (taxonomy scan + 6 perspectives) on a fresh codex session.
# Emits findings.yaml in output dir.
#
# Env vars:
#   REVIEW_BENCH — path to review_bench/ directory from this repo.
#                  Defaults to $SKILL_DIR/../../review_bench.

set -euo pipefail

if [[ $# -lt 1 ]]; then
    echo "Usage: $0 <files_or_dir> [--output-dir DIR]" >&2
    exit 1
fi

TARGET="$1"; shift
OUTPUT_DIR="${OUTPUT_DIR:-./full_review_r1_$(date +%Y%m%d_%H%M%S)}"
while [[ $# -gt 0 ]]; do
    case "$1" in
        --output-dir) OUTPUT_DIR="$2"; shift 2 ;;
        *) echo "Unknown arg: $1" >&2; exit 1 ;;
    esac
done

mkdir -p "$OUTPUT_DIR"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REVIEW_BENCH="${REVIEW_BENCH:-$SCRIPT_DIR/../../../review_bench}"

if [[ ! -f "$REVIEW_BENCH/unified_harness_run.py" ]]; then
    echo "ERROR: unified_harness_run.py not found at $REVIEW_BENCH" >&2
    echo "Set REVIEW_BENCH env var to the correct path." >&2
    exit 2
fi

# If TARGET is a dir matching fixtures/* pattern, use as-is; otherwise construct temp fixture
if [[ -d "$TARGET" ]]; then
    FIXTURE_DIR="$TARGET"
    FIXTURE_NAME="$(basename "$TARGET")"
else
    FIXTURE_NAME="adhoc_$(date +%s)"
    FIXTURE_DIR="$REVIEW_BENCH/fixtures/$FIXTURE_NAME"
    mkdir -p "$FIXTURE_DIR"
    while IFS= read -r f; do
        [[ -f "$f" ]] && cp "$f" "$FIXTURE_DIR/"
    done <<< "$TARGET"
fi

cd "$REVIEW_BENCH"
python3 unified_harness_run.py \
    --fixture "$FIXTURE_NAME" \
    --run-id "r1_$(date +%Y%m%d_%H%M%S)" \
    --replica r1

RESULT_DIR=$(find results -name "codex_high__unified_harness" -type d | sort -r | head -1)
if [[ -z "$RESULT_DIR" ]]; then
    echo "ERROR: no findings produced" >&2
    exit 3
fi

cp "$RESULT_DIR/r1/findings.yaml" "$OUTPUT_DIR/"
cp "$RESULT_DIR/r1/metadata.json" "$OUTPUT_DIR/"
cp "$RESULT_DIR/r1"/turn_*.txt "$OUTPUT_DIR/"

echo ""
echo "=== R1 self-review complete ==="
echo "Findings: $OUTPUT_DIR/findings.yaml"
echo "Full audit: $OUTPUT_DIR/turn_*.txt"
echo ""
echo "Next:"
echo "  1. Fix each finding above confidence threshold in $OUTPUT_DIR/findings.yaml"
echo "  2. Re-run this script until zero findings"
echo "  3. Commit with trailer: Co-Reviewed-By: full-review/round-1"
