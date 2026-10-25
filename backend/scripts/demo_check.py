"""Is the running demo healthy? (`just demo-check`, while `just demo` is running.)

Signs in as the demo investigator through the frontend's API proxy and checks what the demo
script shows: every demo case investigated with its expected risk, the genuine cases LOW, the
TechNova campaign, the watchlist match and its notification, a Quick Check answer, evaluation
results, and (in Microsoft Edge, via Playwright) the printable report. Prints one PASS or FAIL
line per check; the exit code is 1 when any check fails.

    uv run python -m scripts.demo_check [--base-url http://localhost:5173] [--skip-browser]
"""

import argparse
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx2

from app.core.config import REPO_ROOT, get_settings
from app.core.normalize import normalize_phone
from scripts.demo_data import (
    QUICK_CHECK_RISKS,
    TECHNOVA_PHONE,
    demo_cases,
    quick_check_text,
)

CSRF_HEADER = "X-CSRF-Token"
CAMPAIGN_KEYS = ("technova_offer", "technova_fee", "technova_deposit")
WATCHLIST_CASE = "technova_deposit"
PRINT_CASE = "sbi_kyc"
BROWSER_TIMEOUT_SECONDS = 180


@dataclass(frozen=True, slots=True)
class CheckResult:
    name: str
    ok: bool
    detail: str


class _Session:
    def __init__(self, http: httpx2.Client, email: str, password: str) -> None:
        self._http = http
        self._csrf = str(self.get("/api/v1/auth/csrf")["csrf_token"])
        self.post("/api/v1/auth/login", {"email": email, "password": password})

    def get(self, url: str) -> Any:
        response = self._http.get(url)
        response.raise_for_status()
        return response.json()

    def post(self, url: str, body: object) -> Any:
        response = self._http.post(url, json=body, headers={CSRF_HEADER: self._csrf})
        response.raise_for_status()
        return response.json()


def _check(name: str, test: Callable[[], tuple[bool, str]]) -> CheckResult:
    try:
        ok, detail = test()
    except Exception as exc:  # a failed request is a failed check, never a crash
        return CheckResult(name, False, f"{type(exc).__name__}: {exc}"[:200])
    return CheckResult(name, ok, detail)


def run_checks(
    http: httpx2.Client,
    email: str,
    password: str,
    browser: Callable[[str], CheckResult] | None = None,
) -> list[CheckResult]:
    """All checks against the app behind `http`; `browser(case_id)` checks the print page."""
    up = _check("App is up", lambda: (http.get("/health/ready").status_code == 200, "ready"))
    if not up.ok:
        return [up]
    try:
        api = _Session(http, email, password)
    except Exception as exc:
        return [up, CheckResult("Investigator signs in", False, str(exc)[:200])]
    results = [up, CheckResult("Investigator signs in", True, email)]
    cases = {c["title"]: c for c in api.get("/api/v1/cases?limit=200")["items"]}
    specs = demo_cases(datetime.now(UTC))
    by_key = {s.key: cases.get(s.title) for s in specs}
    for spec in specs:
        found = cases.get(spec.title)
        risk = found["risk_level"] if found else None
        results.append(
            CheckResult(
                f"Case investigated: {spec.title}",
                risk == spec.expected_risk,
                f"risk {risk or 'none'} (expected {spec.expected_risk})" if found else "missing",
            )
        )
    genuine = [s for s in specs if s.genuine]
    results.append(
        _check(
            "Genuine cases stay LOW",
            lambda: (
                all((by_key[s.key] or {}).get("risk_level") == "LOW" for s in genuine),
                ", ".join(s.title for s in genuine),
            ),
        )
    )
    results.append(_check("TechNova campaign", lambda: _campaign(api, by_key)))
    results.append(_check("Watchlist match", lambda: _watchlist(api, by_key)))
    results.append(_check("Watchlist notification", lambda: _notification(api, by_key)))
    results.append(_check("Quick Check answers (Hindi)", lambda: _quick_check(api)))
    results.append(_check("Evaluation results", lambda: _evaluation(api)))
    results.append(_check("Dashboard summary", lambda: _dashboard(api, len(specs))))
    if browser is not None:
        print_case = by_key.get(PRINT_CASE)
        results.append(
            browser(print_case["id"])
            if print_case
            else CheckResult("Printable report renders", False, "SBI case missing")
        )
    return results


def _campaign(api: _Session, by_key: dict[str, Any]) -> tuple[bool, str]:
    wanted = {by_key[k]["id"] for k in CAMPAIGN_KEYS if by_key.get(k)}
    for campaign in api.get("/api/v1/campaigns"):
        if wanted and wanted <= {c["id"] for c in campaign["cases"]}:
            return True, f"{campaign['name']}: {len(campaign['cases'])} cases"
    return False, "no campaign holds the three TechNova cases"


def _watchlist(api: _Session, by_key: dict[str, Any]) -> tuple[bool, str]:
    key = f"Phone:{normalize_phone(TECHNOVA_PHONE)}"
    case = by_key.get(WATCHLIST_CASE) or {}
    for item in api.get("/api/v1/watchlist")["items"]:
        if item["entity_key"] == key:
            matched = [m["case_id"] for m in item["recent_matches"]]
            return case.get("id") in matched, f"{item['match_count']} match(es) for {key}"
    return False, f"{key} is not on the watchlist"


def _notification(api: _Session, by_key: dict[str, Any]) -> tuple[bool, str]:
    case = by_key.get(WATCHLIST_CASE) or {}
    result = api.get("/api/v1/notifications")
    linked = [n for n in result["items"] if n["link"] == f"/cases/{case.get('id')}"]
    return bool(linked) and result["unread"] > 0, f"{result['unread']} unread"


def _quick_check(api: _Session) -> tuple[bool, str]:
    answer = api.post("/api/v1/quick-check", {"text": quick_check_text()})
    return answer["risk_level"] in QUICK_CHECK_RISKS, f"risk {answer['risk_level']}"


def _evaluation(api: _Session) -> tuple[bool, str]:
    result = api.get("/api/v1/evaluation")
    return bool(result["headline"]), f"{result['messages']} messages, {result['split']} split"


def _dashboard(api: _Session, expected: int) -> tuple[bool, str]:
    summary = api.get("/api/v1/dashboard/summary?range=30d")
    return summary["total_cases"] >= expected, f"{summary['total_cases']} cases"


def print_check(base_url: str, email: str, password: str) -> Callable[[str], CheckResult]:
    """The printable report of a case, opened in Edge by `e2e/demo/print.demo.ts`."""

    def check(case_id: str) -> CheckResult:
        name = "Printable report renders"
        pnpm = shutil.which("pnpm")
        if pnpm is None:
            return CheckResult(name, False, "pnpm not found")
        env = {
            **os.environ,
            "E2E_BASE_URL": base_url,
            "E2E_EMAIL": email,
            "E2E_PASSWORD": password,
            "E2E_CASE_ID": case_id,
        }
        command = [pnpm, "exec", "playwright", "test", "--config", "playwright.demo.config.ts"]
        try:
            done = subprocess.run(  # noqa: S603 - pnpm from PATH, fixed arguments
                [*command, "print.demo.ts", "--reporter=line"],
                cwd=REPO_ROOT / "frontend",
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=BROWSER_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            return CheckResult(name, False, f"timed out after {BROWSER_TIMEOUT_SECONDS} s")
        tail = (done.stdout or done.stderr).strip().splitlines()[-1:] or [""]
        return CheckResult(name, done.returncode == 0, tail[0][:200])

    return check


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://localhost:5173")
    parser.add_argument("--skip-browser", action="store_true", help="skip the print page check")
    args = parser.parse_args()
    settings = get_settings()
    email, password = settings.demo_user_email, settings.demo_user_password.get_secret_value()
    browser = None if args.skip_browser else print_check(args.base_url, email, password)
    with httpx2.Client(base_url=args.base_url, timeout=60) as http:
        results = run_checks(http, email, password, browser)
    for result in results:
        print(f"{'PASS' if result.ok else 'FAIL'}  {result.name}: {result.detail}")
    failed = sum(not r.ok for r in results)
    print(f"demo-check: {'all passed' if not failed else f'{failed} failed'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
