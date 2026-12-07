"""`just demo` / `just demo-reset`: a fresh offline demo database, then the app on top of it.

Builds `backend/var/demo/vajranex-demo.db` from scratch (the dev database is never touched),
creates the Demo Workspace with an admin, an investigator and a viewer (passwords from `.env`),
investigates the demo cases offline (threat-intel fixtures, rules decision backend, LLM off),
then starts the backend and the frontend and prints where to sign in. Ctrl+C stops both.

    uv run python -m scripts.demo            # reset, seed and serve
    uv run python -m scripts.demo --no-serve # reset and seed only (just demo-reset)
"""

import argparse
import os
import shutil
import signal
import socket
import subprocess
import sys
import time

import httpx2

from scripts.demo_seed import demo_overrides

BACKEND_URL = "http://127.0.0.1:8000"
FRONTEND_URL = "http://localhost:5173"
PORTS = (8000, 5173)
STARTUP_SECONDS = 90
SERVE_ARGS = ("--host", "127.0.0.1", "--port", "8000")


def _port_in_use(port: int) -> bool:
    with socket.socket() as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def _wait_for(url: str, deadline: float) -> bool:
    while time.monotonic() < deadline:
        try:
            if httpx2.get(url, timeout=2).status_code < 500:
                return True
        except httpx2.HTTPError:
            pass
        time.sleep(0.5)
    return False


def _stop(process: subprocess.Popen[bytes]) -> None:
    """Stop a process and its children (pnpm starts Vite as a child)."""
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(  # noqa: S603 - fixed Windows tool and arguments
            ["taskkill", "/T", "/F", "/PID", str(process.pid)],  # noqa: S607 - on PATH everywhere
            capture_output=True,
            check=False,
        )
    else:
        os.killpg(process.pid, signal.SIGTERM)  # type: ignore[attr-defined,unused-ignore]
    process.wait(timeout=15)


def _serve(investigator: str) -> int:
    from app.core.config import BACKEND_ROOT, REPO_ROOT

    pnpm = shutil.which("pnpm")
    if pnpm is None:
        print("demo: pnpm not found on PATH", file=sys.stderr)
        return 1
    # A new session per server so Ctrl+C reaches only this script, which then stops both
    # (ignored on Windows, where taskkill stops the process tree).
    backend = subprocess.Popen(  # noqa: S603 - this interpreter, fixed arguments
        [sys.executable, "-m", "uvicorn", "app.main:create_app", "--factory", *SERVE_ARGS],
        cwd=BACKEND_ROOT,
        start_new_session=True,
    )
    frontend = subprocess.Popen(  # noqa: S603 - pnpm from PATH, fixed arguments
        [pnpm, "dev"], cwd=REPO_ROOT / "frontend", start_new_session=True
    )
    try:
        deadline = time.monotonic() + STARTUP_SECONDS
        if not (
            _wait_for(f"{BACKEND_URL}/health/ready", deadline) and _wait_for(FRONTEND_URL, deadline)
        ):
            print("demo: the app did not start; see the output above", file=sys.stderr)
            return 1
        print(
            f"\ndemo: ready at {FRONTEND_URL}\n"
            f"demo: sign in as {investigator} (password: DEMO_USER_PASSWORD in .env)\n"
            "demo: check it with `just demo-check` in another terminal; Ctrl+C stops the demo\n"
        )
        while backend.poll() is None and frontend.poll() is None:
            time.sleep(1)
        print("demo: a server stopped; shutting down", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        _stop(frontend)
        _stop(backend)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-serve", action="store_true", help="reset and seed only")
    args = parser.parse_args()
    if not args.no_serve and (busy := [p for p in PORTS if _port_in_use(p)]):
        print(f"demo: port {busy} in use; stop `just dev` first", file=sys.stderr)
        return 1
    # Before any setting is read: every process of the demo sees the demo database.
    os.environ.update(demo_overrides())
    os.environ.setdefault("LOG_LEVEL", "WARNING")
    from app.core.config import get_settings
    from app.core.errors import ValidationFailed
    from scripts.demo_seed import seed_demo

    settings = get_settings()
    try:
        seeded = seed_demo(settings)
    except ValidationFailed as exc:
        print(f"demo: {exc.detail}", file=sys.stderr)
        return 1
    except PermissionError:
        print("demo: the demo database is in use; stop the running demo first", file=sys.stderr)
        return 1
    off = [s for s in seeded if s.run_status != "succeeded" or s.risk_level != s.spec.expected_risk]
    for case in off:
        print(
            f"demo: WARNING {case.spec.title}: {case.run_status}, risk {case.risk_level} "
            f"(expected {case.spec.expected_risk})",
            file=sys.stderr,
        )
    print(f"demo: {len(seeded)} cases investigated offline into {settings.database_url}")
    if args.no_serve:
        return 1 if off else 0
    return _serve(settings.demo_user_email)


if __name__ == "__main__":
    sys.exit(main())
