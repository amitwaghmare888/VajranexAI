"""One adapter per threat-intelligence source: how to ask (HTTP request) and how to read the
answer (verdict, score, report link). Keys travel in headers or form bodies, never in URLs,
so they cannot appear in request logs. Parsers also read recorded fixtures.
"""

import base64
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx2

from app.infra.threat_intel.types import Assessment, IndicatorType, SourceName, Verdict

Request = Callable[[httpx2.AsyncClient, str, IndicatorType, str], Awaitable[httpx2.Response]]
Parse = Callable[[int, Any, IndicatorType, str, dict[str, Any]], Assessment]

_VT = "https://www.virustotal.com/api/v3"
_SAFE_BROWSING = "https://safebrowsing.googleapis.com/v4/threatMatches:find"
_URLHAUS = "https://urlhaus-api.abuse.ch/v1"
_ABUSEIPDB = "https://api.abuseipdb.com/api/v2/check"
_IPQS = "https://www.ipqualityscore.com/api/json"
HTTP_NOT_FOUND = 404


@dataclass(frozen=True, slots=True)
class Source:
    name: SourceName
    kinds: frozenset[IndicatorType]
    request: Request
    parse: Parse
    # The settings attribute holding the key (the budget group for IPQS).
    key_setting: str


def _vt_id(kind: IndicatorType, indicator: str) -> str:
    if kind == "url":
        return base64.urlsafe_b64encode(indicator.encode()).decode().rstrip("=")
    return indicator


async def _vt_request(
    http: httpx2.AsyncClient, key: str, kind: IndicatorType, indicator: str
) -> httpx2.Response:
    path = "urls" if kind == "url" else "domains"
    return await http.get(f"{_VT}/{path}/{_vt_id(kind, indicator)}", headers={"x-apikey": key})


def _vt_parse(
    status: int, body: Any, kind: IndicatorType, indicator: str, cfg: dict[str, Any]
) -> Assessment:
    gui = "url" if kind == "url" else "domain"
    ref = f"https://www.virustotal.com/gui/{gui}/{_vt_id(kind, indicator)}"
    if status == HTTP_NOT_FOUND:
        return Assessment("unknown", 0.0, ref, {"reason": "not in VirusTotal"})
    attributes = body["data"]["attributes"]
    stats = attributes.get("last_analysis_stats", {})
    malicious, suspicious = int(stats.get("malicious", 0)), int(stats.get("suspicious", 0))
    engines = sum(int(v) for v in stats.values())
    scores = cfg["scores"]
    detail: dict[str, Any] = {"malicious": malicious, "suspicious": suspicious, "engines": engines}
    if kind == "domain":  # the DNS answers VirusTotal recorded (no lookup of our own)
        records = attributes.get("last_dns_records", [])
        detail["a_records"] = [r["value"] for r in records if r.get("type") == "A"][:3]
    if malicious >= 3:
        return Assessment("malicious", scores["three_or_more"], ref, detail)
    if malicious >= cfg["malicious_min_engines"]:
        return Assessment("malicious", scores["two_engines"], ref, detail)
    if malicious == 1:
        return Assessment("suspicious", scores["one_engine"], ref, detail)
    if suspicious:
        return Assessment("suspicious", scores["suspicious_only"], ref, detail)
    return Assessment("clean" if engines else "unknown", 0.0, ref, detail)


async def _gsb_request(
    http: httpx2.AsyncClient, key: str, kind: IndicatorType, indicator: str
) -> httpx2.Response:
    body = {
        "client": {"clientId": "vajranex-ai", "clientVersion": "1.0"},
        "threatInfo": {
            "threatTypes": [
                "MALWARE",
                "SOCIAL_ENGINEERING",
                "UNWANTED_SOFTWARE",
                "POTENTIALLY_HARMFUL_APPLICATION",
            ],
            "platformTypes": ["ANY_PLATFORM"],
            "threatEntryTypes": ["URL"],
            "threatEntries": [{"url": indicator}],
        },
    }
    return await http.post(_SAFE_BROWSING, json=body, headers={"X-Goog-Api-Key": key})


def _gsb_parse(
    status: int, body: Any, kind: IndicatorType, indicator: str, cfg: dict[str, Any]
) -> Assessment:
    ref = f"https://transparencyreport.google.com/safe-browsing/search?url={quote(indicator)}"
    matches = body.get("matches", []) if isinstance(body, dict) else []
    if not matches:
        return Assessment("clean", 0.0, ref, {"listed": False})
    threats = sorted({str(m.get("threatType")) for m in matches})
    return Assessment("malicious", cfg["listed_score"], ref, {"listed": True, "threats": threats})


async def _urlhaus_request(
    http: httpx2.AsyncClient, key: str, kind: IndicatorType, indicator: str
) -> httpx2.Response:
    endpoint, field = ("url", "url") if kind == "url" else ("host", "host")
    return await http.post(
        f"{_URLHAUS}/{endpoint}/", data={field: indicator}, headers={"Auth-Key": key}
    )


def _urlhaus_parse(
    status: int, body: Any, kind: IndicatorType, indicator: str, cfg: dict[str, Any]
) -> Assessment:
    query = body.get("query_status") if isinstance(body, dict) else None
    if query != "ok":
        return Assessment("clean", 0.0, None, {"listed": False, "query_status": query})
    detail = {
        "listed": True,
        "url_status": body.get("url_status"),
        "threat": body.get("threat"),
        "tags": body.get("tags") or [],
    }
    return Assessment("malicious", cfg["listed_score"], body.get("urlhaus_reference"), detail)


async def _abuseipdb_request(
    http: httpx2.AsyncClient, key: str, kind: IndicatorType, indicator: str
) -> httpx2.Response:
    return await http.get(
        _ABUSEIPDB,
        params={"ipAddress": indicator, "maxAgeInDays": "90"},
        headers={"Key": key, "Accept": "application/json"},
    )


def _abuseipdb_parse(
    status: int, body: Any, kind: IndicatorType, indicator: str, cfg: dict[str, Any]
) -> Assessment:
    data = body["data"]
    confidence = int(data.get("abuseConfidenceScore", 0))
    detail = {
        "abuse_confidence": confidence,
        "total_reports": data.get("totalReports"),
        "country": data.get("countryCode"),
        "isp": data.get("isp"),
    }
    ref = f"https://www.abuseipdb.com/check/{indicator}"
    verdict: Verdict = "clean"
    if confidence >= cfg["malicious_min"]:
        verdict = "malicious"
    elif confidence >= cfg["suspicious_min"]:
        verdict = "suspicious"
    return Assessment(verdict, round(confidence / 100, 2), ref, detail)


async def _ipqs_url_request(
    http: httpx2.AsyncClient, key: str, kind: IndicatorType, indicator: str
) -> httpx2.Response:
    return await http.post(f"{_IPQS}/url", data={"key": key, "url": indicator, "strictness": "0"})


def _ipqs_url_parse(
    status: int, body: Any, kind: IndicatorType, indicator: str, cfg: dict[str, Any]
) -> Assessment:
    if not body.get("success", False):
        return Assessment("unknown", 0.0, None, {"reason": str(body.get("message", ""))[:200]})
    risk = int(body.get("risk_score", 0))
    flags = [f for f in ("phishing", "malware", "suspicious", "parking", "spamming") if body.get(f)]
    detail = {"risk_score": risk, "flags": flags, "domain_age": body.get("domain_age")}
    ref = "https://www.ipqualityscore.com/threat-feeds/malicious-url-scanner"
    if "phishing" in flags or "malware" in flags or risk >= cfg["malicious_min"]:
        return Assessment("malicious", round(max(risk, cfg["malicious_min"]) / 100, 2), ref, detail)
    if "suspicious" in flags or risk >= cfg["suspicious_min"]:
        return Assessment("suspicious", round(risk / 100, 2), ref, detail)
    return Assessment("clean", round(risk / 100, 2), ref, detail)


async def _ipqs_phone_request(
    http: httpx2.AsyncClient, key: str, kind: IndicatorType, indicator: str
) -> httpx2.Response:
    return await http.post(
        f"{_IPQS}/phone", data={"key": key, "phone": indicator, "country[]": "IN"}
    )


def _ipqs_phone_parse(
    status: int, body: Any, kind: IndicatorType, indicator: str, cfg: dict[str, Any]
) -> Assessment:
    if not body.get("success", False):
        return Assessment("unknown", 0.0, None, {"reason": str(body.get("message", ""))[:200]})
    fraud = int(body.get("fraud_score", 0))
    detail = {
        "fraud_score": fraud,
        "valid": body.get("valid"),
        "voip": body.get("VOIP"),
        "recent_abuse": body.get("recent_abuse"),
        "risky": body.get("risky"),
        "carrier": body.get("carrier"),
        "line_type": body.get("line_type"),
        "prepaid": body.get("prepaid"),
    }
    ref = "https://www.ipqualityscore.com/free-phone-number-lookup"
    if body.get("recent_abuse") or fraud >= cfg["malicious_min"]:
        return Assessment(
            "malicious", round(max(fraud, cfg["malicious_min"]) / 100, 2), ref, detail
        )
    if body.get("VOIP") or body.get("risky") or fraud >= cfg["suspicious_min"]:
        score = max(fraud, cfg["suspicious_min"]) / 100
        return Assessment("suspicious", round(score, 2), ref, detail)
    return Assessment("clean", round(fraud / 100, 2), ref, detail)


SOURCES: dict[SourceName, Source] = {
    "virustotal": Source(
        "virustotal", frozenset({"url", "domain"}), _vt_request, _vt_parse, "virustotal_api_key"
    ),
    "safe_browsing": Source(
        "safe_browsing",
        frozenset({"url"}),
        _gsb_request,
        _gsb_parse,
        "google_safe_browsing_api_key",
    ),
    "urlhaus": Source(
        "urlhaus",
        frozenset({"url", "domain"}),
        _urlhaus_request,
        _urlhaus_parse,
        "urlhaus_auth_key",
    ),
    "abuseipdb": Source(
        "abuseipdb", frozenset({"ip"}), _abuseipdb_request, _abuseipdb_parse, "abuseipdb_api_key"
    ),
    "ipqs_url": Source(
        "ipqs_url", frozenset({"url"}), _ipqs_url_request, _ipqs_url_parse, "ipqs_api_key"
    ),
    "ipqs_phone": Source(
        "ipqs_phone", frozenset({"phone"}), _ipqs_phone_request, _ipqs_phone_parse, "ipqs_api_key"
    ),
}
