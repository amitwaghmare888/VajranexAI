# Adapted from KAVACH by Shlok Shah (github.com/shlokkokk/kavach), used with the author's permission. Re-implemented in Python for VAJRANEX AI.  # noqa: E501
"""Local URL analysis (KAVACH `urlLinkAnalyzer.service.js` and `link_analyzer.py`, ported).

Kept from KAVACH: the shortener, suspicious-TLD and trusted-domain
lists, and the IP-host, `@`, punycode and phishing-keyword checks. VAJRANEX adds refanging
(`hxxp`, `[.]`), canonical URLs and registered domains (`core/normalize`), a brand-lookalike
check (edit distance against Indian brands and their official domains) and an excessive-
subdomain check. Each check is a separate heuristic with its own severity and confidence
(family `url_heuristic`), instead of KAVACH's single summed risk score.

KAVACH resolved domains with a DNS lookup before querying AbuseIPDB; VAJRANEX never contacts
anything about an evidence URL except threat-intelligence APIs, so IPs come only from IP
hosts or from VirusTotal's recorded DNS answers.
"""

import ipaddress
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from app.core.normalize import canonical_url, registered_domain
from app.core.schemas import Severity

SHORTENER_DOMAINS = frozenset(
    {
        "bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "buff.ly", "cutt.ly",
        "shorturl.at", "rb.gy", "rebrand.ly", "tiny.cc", "t.ly", "snip.ly", "rebrandly.com",
        "v.gd", "tiny.one", "short.io", "bit.do", "bl.ink", "lnky.in",
    }
)  # fmt: skip
SUSPICIOUS_TLDS = frozenset(
    {
        "zip", "xyz", "top", "click", "work", "party", "gq", "tk", "ml", "cf", "ga", "icu",
        "monster", "quest", "stream", "cam", "bid", "gdn", "review", "trade", "date", "loan",
        "win", "racing", "download", "fun", "site", "online", "live",
    }
)  # fmt: skip
# Official registered domains (KAVACH's trusted list, trimmed to registered domains).
TRUSTED_DOMAINS = {
    "whatsapp.com": "WhatsApp", "wa.me": "WhatsApp", "t.me": "Telegram",
    "telegram.org": "Telegram", "facebook.com": "Facebook", "linkedin.com": "LinkedIn",
    "twitter.com": "Twitter/X", "x.com": "Twitter/X", "instagram.com": "Instagram",
    "youtube.com": "YouTube", "indeed.com": "Indeed", "glassdoor.com": "Glassdoor",
    "naukri.com": "Naukri", "internshala.com": "Internshala", "google.com": "Google",
    "microsoft.com": "Microsoft", "github.com": "GitHub", "gov.in": "Government of India",
    "nic.in": "NIC India",
}  # fmt: skip
# Brands impersonated in Indian scams, with their official registered domains.
BRANDS: dict[str, tuple[str, ...]] = {
    "sbi": ("sbi.co.in", "onlinesbi.sbi", "sbi"),
    "hdfc": ("hdfcbank.com", "hdfc.com"),
    "icici": ("icicibank.com",),
    "axis": ("axisbank.com",),
    "kotak": ("kotak.com",),
    "pnb": ("pnbindia.in",),
    "paytm": ("paytm.com",),
    "phonepe": ("phonepe.com",),
    "npci": ("npci.org.in",),
    "amazon": ("amazon.in", "amazon.com"),
    "flipkart": ("flipkart.com",),
    "irctc": ("irctc.co.in",),
    "uidai": ("uidai.gov.in",),
    "aadhaar": ("uidai.gov.in",),
    "incometax": ("incometax.gov.in",),
    "epfo": ("epfindia.gov.in",),
    "indiapost": ("indiapost.gov.in",),
    "airtel": ("airtel.in",),
    "jio": ("jio.com",),
    "naukri": ("naukri.com",),
}
# How each brand is named in messages; the first name is the display name.
BRAND_NAMES: dict[str, tuple[str, ...]] = {
    "sbi": ("SBI", "State Bank of India"),
    "hdfc": ("HDFC", "HDFC Bank"),
    "icici": ("ICICI", "ICICI Bank"),
    "axis": ("Axis Bank",),
    "kotak": ("Kotak", "Kotak Mahindra Bank"),
    "pnb": ("PNB", "Punjab National Bank"),
    "paytm": ("Paytm",),
    "phonepe": ("PhonePe",),
    "npci": ("NPCI",),
    "amazon": ("Amazon",),
    "flipkart": ("Flipkart",),
    "irctc": ("IRCTC",),
    "uidai": ("UIDAI",),
    "aadhaar": ("Aadhaar", "UIDAI"),
    "incometax": ("Income Tax Department", "Income Tax"),
    "epfo": ("EPFO", "EPF"),
    "indiapost": ("India Post",),
    "airtel": ("Airtel",),
    "jio": ("Jio",),
    "naukri": ("Naukri",),
}
_BRAND_RE = {
    brand: re.compile(r"\b(?:" + "|".join(re.escape(n) for n in names) + r")\b", re.IGNORECASE)
    for brand, names in BRAND_NAMES.items()
}
# Links, domains and emails are masked before looking for brand names, so a look-alike domain
# is never read as the message naming the brand (that would corroborate itself).
_LINKISH_RE = re.compile(r"(?:https?://|hxxps?://|www\.)\S+|\S*@\S+|\b[\w-]+(?:\.[\w-]+)+\S*")
PHISHING_HINTS = re.compile(
    r"(login|log-in|signin|verify|secure|bank|password|account|update|confirm|urgent|kyc|otp|"
    r"aadhaar|pan-?card|refund|reward|kyc-update)",
    re.IGNORECASE,
)
MAX_SUBDOMAINS = 3
MAX_BRAND_DISTANCE = 1  # "hdfcbnk" is one edit from "hdfcbank"


@dataclass(frozen=True, slots=True)
class Heuristic:
    name: str
    detail: str
    severity: Severity
    confidence: float
    brand: str | None = None  # the imitated brand, for `brand_lookalike`


@dataclass(frozen=True, slots=True)
class UrlFacts:
    url: str  # canonical
    domain: str | None  # registered domain
    host: str
    ip_host: str | None  # the host when it is an IP address
    trusted: str | None  # the platform, when the domain is on the trusted list
    heuristics: list[Heuristic]


def analyse(raw_url: str) -> UrlFacts | None:
    """Local facts and heuristics for one URL; None when it is not a usable URL."""
    url = canonical_url(raw_url)
    if url is None:
        return None
    host = (urlsplit(url).hostname or "").lower()
    domain = registered_domain(url)
    ip_host = host if _is_ip(host) else None
    trusted = _trusted(domain)
    if trusted:
        return UrlFacts(url, domain, host, ip_host, trusted, [])
    return UrlFacts(url, domain, host, ip_host, None, _heuristics(url, host, domain, ip_host))


def _heuristics(url: str, host: str, domain: str | None, ip_host: str | None) -> list[Heuristic]:
    found: list[Heuristic] = []
    tld = host.rsplit(".", 1)[-1] if "." in host else ""
    if domain in SHORTENER_DOMAINS:
        found.append(
            Heuristic("shortener", "A URL shortener hides the destination.", "MEDIUM", 0.5)
        )
    if tld in SUSPICIOUS_TLDS:
        found.append(
            Heuristic(
                "suspicious_tld", f"Top-level domain .{tld} is common in abuse.", "MEDIUM", 0.45
            )
        )
    if ip_host:
        found.append(Heuristic("ip_host", "An IP address is used instead of a name.", "HIGH", 0.6))
    if "@" in urlsplit(url).netloc:
        found.append(
            Heuristic("at_symbol", "An @ in the address hides the real host.", "HIGH", 0.6)
        )
    if "xn--" in host:
        found.append(Heuristic("punycode", "Punycode host (look-alike characters).", "HIGH", 0.65))
    if PHISHING_HINTS.search(url):
        found.append(
            Heuristic(
                "login_keywords", "Login, KYC or verification words in the link.", "MEDIUM", 0.4
            )
        )
    if not ip_host and host.count(".") - (domain or host).count(".") > MAX_SUBDOMAINS:
        found.append(
            Heuristic("excessive_subdomains", "Unusually many subdomains.", "MEDIUM", 0.45)
        )
    brand = lookalike_brand(domain)
    if brand:
        found.append(
            Heuristic(
                "brand_lookalike",
                f"Looks like {BRAND_NAMES[brand][0]} but is not one of its official domains.",
                "HIGH",
                0.75,
                brand,
            )
        )
    return found


def lookalike_brand(domain: str | None) -> str | None:
    """The brand a domain imitates: it contains the brand name, or is one edit away from an
    official domain label, without being an official domain."""
    if not domain:
        return None
    official = {d for domains in BRANDS.values() for d in domains}
    if domain in official:
        return None
    label = domain.split(".", 1)[0]
    parts = re.split(r"[-_]", label)
    for brand, domains in BRANDS.items():
        if brand in parts or (len(brand) >= 5 and brand in label):
            return brand
        for official_domain in domains:
            official_label = official_domain.split(".", 1)[0]
            if (
                len(official_label) >= 5
                and edit_distance(label, official_label) <= MAX_BRAND_DISTANCE
            ):
                return brand
    return None


def brands_in(text: str) -> list[tuple[str, str]]:
    """(brand, phrase as written) for each brand the text names outside links and emails."""
    plain = _LINKISH_RE.sub(" ", text or "")
    return [(brand, m.group(0)) for brand, rx in _BRAND_RE.items() if (m := rx.search(plain))]


def edit_distance(a: str, b: str) -> int:
    """Levenshtein distance (insertions, deletions, substitutions)."""
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        current = [i]
        for j, cb in enumerate(b, start=1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def _trusted(domain: str | None) -> str | None:
    """The platform or brand of a trusted or official domain (no heuristics apply to it)."""
    if not domain:
        return None
    for trusted, name in TRUSTED_DOMAINS.items():
        if domain == trusted or domain.endswith("." + trusted):
            return name
    for brand, domains in BRANDS.items():
        if domain in domains:
            return brand.upper()
    return None


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    return True
