"""Local URL heuristics (KAVACH port plus brand look-alikes)."""

import pytest

from app.tools.url_intel import (
    BRAND_NAMES,
    BRANDS,
    analyse,
    brands_in,
    edit_distance,
    lookalike_brand,
)


def names(url: str) -> list[str]:
    facts = analyse(url)
    assert facts is not None
    return [h.name for h in facts.heuristics]


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("http://sbi-kyc-update.in/login", ["login_keywords", "brand_lookalike"]),
        ("http://hdfcbnk.com/offer", ["brand_lookalike"]),
        ("http://203.0.113.45/pay", ["ip_host"]),
        ("https://bit.ly/3xYz", ["shortener"]),
        ("http://a.b.c.d.e.example.xyz/", ["suspicious_tld", "excessive_subdomains"]),
        ("http://xn--pypal-4ve.com/", ["punycode"]),
        ("http://user@evil.example.in/", ["at_symbol"]),
        ("https://www.example.in/about", []),
    ],
)
def test_heuristics(url: str, expected: list[str]) -> None:
    assert names(url) == expected


def test_official_and_trusted_domains_get_no_heuristics() -> None:
    hdfc, whatsapp = analyse("https://www.hdfcbank.com/login"), analyse("https://wa.me/9198765")

    assert hdfc is not None
    assert whatsapp is not None
    assert (hdfc.trusted, hdfc.heuristics) == ("HDFC", [])
    assert (whatsapp.trusted, whatsapp.heuristics) == ("WhatsApp", [])


def test_domains_hosts_and_ips() -> None:
    facts = analyse("hxxp://Login.SBI-KYC-Update[.]in/verify?x=1")
    ip = analyse("http://203.0.113.45/pay")

    assert facts is not None
    assert (facts.url, facts.domain, facts.host) == (
        "http://login.sbi-kyc-update.in/verify?x=1",
        "sbi-kyc-update.in",
        "login.sbi-kyc-update.in",
    )
    assert ip is not None
    assert (ip.ip_host, ip.domain) == ("203.0.113.45", None)


def test_brand_matching() -> None:
    assert edit_distance("hdfcbnk", "hdfcbank") == 1
    assert lookalike_brand("paytm-refund.in") == "paytm"
    assert lookalike_brand("amazon-prize.xyz") == "amazon"
    assert lookalike_brand("amazon.in") is None
    assert lookalike_brand("technova-careers.in") is None


def test_brand_names_outside_links_and_emails() -> None:
    text = (
        "Dear State Bank of India customer, update KYC at http://sbi-kyc-update.in/login or "
        "hdfcbnk.com/offer, mail help@paytm-refund.in"
    )

    assert brands_in(text) == [("sbi", "State Bank of India")]
    assert brands_in("Update at hxxp://sbi-kyc[.]in/x or www.sbi-help.in") == []
    assert brands_in("Aapka SBI account band ho jayega") == [("sbi", "SBI")]
    assert set(BRAND_NAMES) == set(BRANDS)


def test_the_lookalike_heuristic_names_the_brand() -> None:
    facts = analyse("http://sbi-kyc-update.in/login")
    assert facts is not None
    [lookalike] = [h for h in facts.heuristics if h.name == "brand_lookalike"]
    assert (lookalike.brand, lookalike.detail) == (
        "sbi",
        "Looks like SBI but is not one of its official domains.",
    )
