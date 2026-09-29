"""Canonical forms for identifiers, so the same phone, email, URL or domain always gets one value.

Everything here is offline and deterministic: no DNS lookups, no HTTP requests, and the public
suffix list comes from the snapshot bundled with tldextract.
"""

import ipaddress
import re
from functools import cache
from urllib.parse import urlsplit, urlunsplit

import phonenumbers
import tldextract

DEFAULT_PHONE_REGION = "IN"

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s.]+$")
_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.-]*://", re.IGNORECASE)
# Defanged forms used in threat reports and forwarded scam messages.
_DEFANG_SCHEME_RE = re.compile(r"^hxxp(s?)://", re.IGNORECASE)
_DEFANG_DOT_RE = re.compile(r"\[\.\]|\(\.\)|\{\.\}|\[dot\]", re.IGNORECASE)
_DEFAULT_PORTS = {"http": 80, "https": 443}
_ORG_TRAILING_PUNCT = ".,;:!?'\"-"


def normalize_phone(raw: str, region: str = DEFAULT_PHONE_REGION) -> str | None:
    """Return the E.164 form of `raw` (e.g. "+919876543210"), or None if it is not a valid number.

    Numbers without a country code are read as `region` (India by default). Handles spaces,
    dashes, brackets, trunk prefix 0, international prefix 00 and non-ASCII digits
    (e.g. Devanagari).
    """
    try:
        number = phonenumbers.parse(raw, region)
    except phonenumbers.NumberParseException:
        return None
    if not phonenumbers.is_valid_number(number):
        return None
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


def organization_name(raw: str) -> str:
    """Display form of an organisation name: trimmed, inner whitespace collapsed, trailing
    punctuation removed ("TechNova  Solutions Pvt Ltd." -> "TechNova Solutions Pvt Ltd")."""
    return " ".join(raw.split()).rstrip(_ORG_TRAILING_PUNCT).rstrip()


def organization_key(raw: str) -> str:
    """Comparison form of an organisation name (graph key value and claim merge key)."""
    return organization_name(raw).casefold()


def normalize_email(raw: str) -> str | None:
    """Return the lowercased, trimmed address without `mailto:`, or None if malformed."""
    value = raw.strip().removeprefix("mailto:").lower()
    return value if _EMAIL_RE.fullmatch(value) else None


def canonical_url(raw: str) -> str | None:
    """Return a canonical URL string, or None if `raw` has no usable host.

    Steps: refang (`hxxp`, `[.]`), assume `http://` when no scheme is given, lowercase the scheme
    and host, IDNA-encode (punycode) the host, drop default ports and the fragment, and use `/`
    for an empty path. Path and query are kept as written. The URL is never fetched.
    """
    value = _DEFANG_DOT_RE.sub(".", raw.strip())
    value = _DEFANG_SCHEME_RE.sub(r"http\1://", value)
    if not _SCHEME_RE.match(value):
        value = f"http://{value}"
    try:
        parts = urlsplit(value)
        host = parts.hostname
        port = parts.port
        # A usable host has no whitespace and a dot, unless it is an IP address.
        if not host or any(ch.isspace() for ch in host):
            return None
        if "." not in host and not _is_ip(host):
            return None
        host = _encode_host(host)
    except (ValueError, UnicodeError):
        return None

    scheme = parts.scheme.lower()
    netloc = f"[{host}]" if ":" in host else host
    if port is not None and _DEFAULT_PORTS.get(scheme) != port:
        netloc = f"{netloc}:{port}"
    userinfo = parts.netloc.rpartition("@")[0] if "@" in parts.netloc else ""
    if userinfo:
        netloc = f"{userinfo}@{netloc}"
    return urlunsplit((scheme, netloc, parts.path or "/", parts.query, ""))


def registered_domain(url_or_host: str) -> str | None:
    """Return the registrable domain (e.g. "sbi.co.in" for "https://login.sbi.co.in/x").

    Returns None for IP addresses and hosts without a public suffix (e.g. "localhost").
    """
    url = canonical_url(url_or_host)
    host = urlsplit(url).hostname if url else None
    if not host or _is_ip(host):
        return None
    return _suffix_extractor()(host).top_domain_under_public_suffix or None


def _encode_host(host: str) -> str:
    """Lowercase and IDNA-encode a hostname; IP literals are returned unchanged."""
    host = host.lower().rstrip(".")
    if _is_ip(host):
        return host
    return host.encode("idna").decode("ascii")


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


@cache
def _suffix_extractor() -> tldextract.TLDExtract:
    """Offline extractor: bundled suffix snapshot only, no network and no cache writes."""
    return tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)


_LAST_DOT_RE = re.compile(r"\.(?=[^./]+(?:[/:?#]|$))")


def defang(value: str) -> str:
    """Make a URL or domain non-clickable for display: `hxxp://technova-careers[.]in/apply`.

    Only the dot before the top-level label is bracketed, as threat reports usually do.
    """
    value = re.sub(r"^http", "hxxp", value, flags=re.IGNORECASE)
    return _LAST_DOT_RE.sub("[.]", value, count=1)


def mask_phone(value: str) -> str:
    """Mask a phone for overviews: "+91 98765 43210" or "+919876543210" -> "+91 98••• ••210"."""
    digits = re.sub(r"\D", "", value)
    if len(digits) < 8:
        return value
    indian = digits.startswith("91") and len(digits) == 12
    national = digits[2:] if indian else digits
    prefix = "+91 " if indian else ("+" if value.lstrip().startswith("+") else "")
    return f"{prefix}{national[:2]}••• ••{national[-3:]}"


def safe_label(entity_type: str, label: str) -> str:
    """Display form for overviews and graphs: phones masked, links and domains defanged."""
    if entity_type == "Phone":
        return mask_phone(label)
    if entity_type in ("URL", "Domain"):
        return defang(label)
    return label
