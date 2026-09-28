"""Run a file parser in a separate Python process with a deadline (security-hardening skill:
a malformed PDF or audio file must not hang or crash the API).

The child runs `python -m app.tools.parsers <parser> <path>` and prints one JSON object. A
timeout kills it; any failure is returned as `{"error": ...}`, never raised.
"""

import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.core.config import BACKEND_ROOT

# parser name, file path, string options -> parser output (or {"error": ...}).
ParserRunner = Callable[..., dict[str, Any]]
DEFAULT_TIMEOUT_SECONDS = 30.0
# The parent never needs more than this much of the child's output.
MAX_OUTPUT_BYTES = 8 * 1024 * 1024


def run_parser(
    parser: str, path: Path, *options: str, timeout: float = DEFAULT_TIMEOUT_SECONDS
) -> dict[str, Any]:
    """Result of `parser` on `path` (with string `options`), or `{"error": reason}` on timeout,
    crash or bad output."""
    try:
        done = subprocess.run(  # noqa: S603 - fixed interpreter and module, no shell
            [sys.executable, "-m", "app.tools.parsers", parser, str(path), *options],
            cwd=BACKEND_ROOT,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"error": f"timed out after {timeout:.0f} s"}
    except OSError as exc:
        return {"error": f"could not start the parser ({type(exc).__name__})"}
    if done.returncode != 0:
        return {"error": f"parser exited with code {done.returncode}"}
    try:
        result = json.loads(done.stdout[:MAX_OUTPUT_BYTES])
    except json.JSONDecodeError:
        return {"error": "parser returned invalid output"}
    return result if isinstance(result, dict) else {"error": "parser returned invalid output"}
