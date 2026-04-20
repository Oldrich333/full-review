# AX: SCRIPT | SUM: chunk fixtures, split windows, call adapter, extract findings, union, emit metadata | SIG: v1
#!/usr/bin/env python3
"""Chunked-reread reviewer — split fixture into overlapping windows, review each
independently, then union findings and map line numbers back to original files.

Hypothesis to test: a single model, given smaller digestible chunks, catches
more bugs than the same model given the whole file at once.

Usage:
  chunked_run.py --fixture librarian_ce7e89d --model codex_high --chunk-lines 250 --overlap 30
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from lib import adapters, normalize, prompts
from lib.union import union_findings


BENCH_ROOT = Path(__file__).parent


CHUNK_PROMPT = """You are reviewing a CHUNK of a larger Python source file.
The full file has been split into overlapping windows for review; you see
one window. Lines outside this window exist and call / are called by code
you can see.

For each bug you find, use LINE NUMBERS FROM THE FULL FILE (shown at the
start of each line as LNNN:). If a bug's root cause is outside this chunk
but visible through a call in this chunk, still report it with the invariant
and note the cross-chunk dependence.

FILE: {filename}
CHUNK: lines {lo}-{hi} of {total}

{chunk_block}

{output_contract}
""".strip()


def _chunk_file(text: str, chunk: int, overlap: int):
    lines = text.splitlines()
    total = len(lines)
    pos = 0
    while pos < total:
        end = min(pos + chunk, total)
        # annotate each line with its number for easy reference
        numbered = "\n".join(f"L{pos + i + 1:04d}: {line}" for i, line in enumerate(lines[pos:end]))
        yield pos + 1, end, numbered, total
        if end >= total:
            break
        pos = end - overlap


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", required=True)
    ap.add_argument("--model", required=True, choices=list(adapters.ADAPTERS.keys()))
    ap.add_argument("--chunk-lines", type=int, default=250)
    ap.add_argument("--overlap", type=int, default=30)
    ap.add_argument("--run-id", default=f"chunked_{time.strftime('%Y-%m-%d_%H%M%S')}")
    args = ap.parse_args()

    fdir = BENCH_ROOT / "fixtures" / args.fixture
    out_dir = BENCH_ROOT / "results" / args.run_id / args.fixture / f"{args.model}__chunked" / "r1"
    out_dir.mkdir(parents=True, exist_ok=True)

    all_findings_per_chunk: list[list[dict]] = []
    chunk_metas: list[dict] = []
    adapter = adapters.ADAPTERS[args.model]

    total_tokens = 0
    total_elapsed = 0.0

    for py in sorted(fdir.glob("*.py")):
        text = py.read_text()
        for lo, hi, block, total in _chunk_file(text, args.chunk_lines, args.overlap):
            prompt = CHUNK_PROMPT.format(
                filename=py.name, lo=lo, hi=hi, total=total,
                chunk_block=block, output_contract=prompts.OUTPUT_CONTRACT,
            )
            print(f"[chunk] {py.name} {lo}-{hi}/{total}")
            try:
                result = adapter(prompt)
            except Exception as exc:  # noqa: BLE001
                print(f"[fail] {py.name} chunk {lo}-{hi}: {exc}")
                continue
            findings_blob = normalize.extract_findings(result.raw_stdout)
            findings = findings_blob.get("findings", [])
            # map file to basename
            for f in findings:
                if not f.get("file"):
                    f["file"] = py.name
            all_findings_per_chunk.append(findings)
            chunk_metas.append({
                "file": py.name, "lo": lo, "hi": hi,
                "tokens_out": result.tokens_out,
                "elapsed": round(result.elapsed_seconds, 2),
                "findings": len(findings),
            })
            total_tokens += result.tokens_out or 0
            total_elapsed += result.elapsed_seconds

    unioned, _ = union_findings(all_findings_per_chunk)
    (out_dir / "findings.yaml").write_text(yaml.safe_dump({"findings": unioned}, sort_keys=False))
    meta = {
        "fixture": args.fixture,
        "strategy": "chunked",
        "model": args.model,
        "provider": "chunked_orchestrator",
        "model_id": args.model,
        "elapsed_seconds": round(total_elapsed, 2),
        "exit_code": 0,
        "tokens_out": total_tokens or None,
        "findings_count": len(unioned),
        "parse_error": None,
        "run_id": args.run_id,
        "replica": "r1",
        "chunk_count": len(chunk_metas),
        "chunks": chunk_metas,
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2))
    print(f"[ok] chunked {args.model}: {len(unioned)} findings from {len(chunk_metas)} chunks in {total_elapsed:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
