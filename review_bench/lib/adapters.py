# AX: SCRIPT | SUM: run providers,invoke codex/gemini/claude CLIs,parse output,extract tokens,emit result | SIG: v1
"""Model adapters — unified shell-based invocation.

Each adapter returns (stdout, stderr, elapsed_seconds, exit_code).
Token accounting is best-effort — each provider exposes it differently.
"""
from __future__ import annotations

import os
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ModelResult:
    provider: str
    model: str
    raw_stdout: str
    raw_stderr: str
    elapsed_seconds: float
    exit_code: int
    tokens_in: int | None = None
    tokens_out: int | None = None
    cost_estimate_usd: float | None = None
    extras: dict = field(default_factory=dict)


def _run(cmd: list[str], stdin_text: str, timeout: int, env: dict | None = None) -> tuple[str, str, float, int]:
    t0 = time.monotonic()
    proc = subprocess.run(
        cmd,
        input=stdin_text,
        capture_output=True,
        text=True,
        timeout=timeout,
        env={**os.environ, **(env or {})},
    )
    return proc.stdout, proc.stderr, time.monotonic() - t0, proc.returncode


def run_codex(prompt: str, tier: str = "high", timeout: int = 1200) -> ModelResult:
    """Invokes Codex CLI via the shell wrapper at $CODEX_CLI_WRAPPER.

    The wrapper must accept --high | --medium | --spark as its first arg and
    read the prompt from stdin. See runners/README.md for an example wrapper.
    """
    wrapper = os.environ.get("CODEX_CLI_WRAPPER", "ask-codex.sh")
    flag = {"high": "--high", "medium": "--medium", "spark": "--spark"}[tier]
    stdout, stderr, elapsed, rc = _run(
        [wrapper, flag],
        prompt,
        timeout,
    )
    # Parse "tokens used" trailer if present
    tok = None
    for line in stdout.splitlines():
        if line.strip().startswith("tokens used"):
            continue
        # next line has the count
    # crude but works for current Codex wrapper output
    for line in stdout.splitlines():
        s = line.strip()
        if s.isdigit() and int(s) < 10_000_000:
            tok = int(s)
            break
    return ModelResult(
        provider="codex",
        model=f"gpt-5.4-{tier}" if tier != "spark" else "gpt-5.3-spark",
        raw_stdout=stdout,
        raw_stderr=stderr,
        elapsed_seconds=elapsed,
        exit_code=rc,
        tokens_in=None,
        tokens_out=tok,
    )


def run_gemini(prompt: str, tier: str = "flash", timeout: int = 600) -> ModelResult:
    """Invokes Gemini CLI via the shell wrapper at $GEMINI_CLI_WRAPPER."""
    wrapper = os.environ.get("GEMINI_CLI_WRAPPER", "ask-gemini.sh")
    flag = {"flash": "--flash", "pro": "--pro"}[tier]
    stdout, stderr, elapsed, rc = _run(
        [wrapper, flag],
        prompt,
        timeout,
    )
    return ModelResult(
        provider="gemini",
        model=f"gemini-3-{tier}-preview",
        raw_stdout=stdout,
        raw_stderr=stderr,
        elapsed_seconds=elapsed,
        exit_code=rc,
    )


def run_claude_cli(prompt: str, model: str = "sonnet", timeout: int = 1200) -> ModelResult:
    """Claude via `claude` CLI in non-interactive mode.

    Uses the -p flag for print-and-exit. Token usage reported in --verbose
    mode but we parse what we can.
    """
    # --model sonnet|opus, --max-turns 1 for single-shot
    stdout, stderr, elapsed, rc = _run(
        ["claude", "--print", "--model", model],
        prompt,
        timeout,
    )
    return ModelResult(
        provider="claude",
        model=model,
        raw_stdout=stdout,
        raw_stderr=stderr,
        elapsed_seconds=elapsed,
        exit_code=rc,
    )


ADAPTERS = {
    "codex_high": lambda p: run_codex(p, tier="high"),
    "codex_medium": lambda p: run_codex(p, tier="medium"),
    "codex_spark": lambda p: run_codex(p, tier="spark"),
    "gemini_flash": lambda p: run_gemini(p, tier="flash"),
    "gemini_pro": lambda p: run_gemini(p, tier="pro"),
    "claude_sonnet": lambda p: run_claude_cli(p, model="sonnet"),
    "claude_opus": lambda p: run_claude_cli(p, model="opus"),
}
