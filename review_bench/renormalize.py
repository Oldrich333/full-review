# AX: SCRIPT | SUM: rescan raw_stdout.txt files, extract findings, write findings.yaml, sync metadata counters | SIG: v1
#!/usr/bin/env python3
"""Re-extract findings from raw_stdout.txt for all replicas in a run.
Useful after normalize.py improvements — repairs past parse failures without
re-running the models.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from lib.normalize import extract_findings


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: renormalize.py results/<run_id>/")
        return 1
    root = Path(sys.argv[1])
    patched = 0
    for raw_path in root.rglob("raw_stdout.txt"):
        blob = extract_findings(raw_path.read_text())
        (raw_path.parent / "findings.yaml").write_text(yaml.safe_dump(blob, sort_keys=False))
        meta_path = raw_path.parent / "metadata.json"
        if meta_path.exists():
            meta = json.loads(meta_path.read_text())
            meta["findings_count"] = len(blob["findings"])
            meta["parse_error"] = blob.get("raw_parse_error")
            meta_path.write_text(json.dumps(meta, indent=2))
        patched += 1
    print(f"[ok] renormalized {patched} replicas under {root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
