"""Identifier normalization: Indian phone formats, emails, URLs and registered domains."""

import pytest

from app.core.normalize import (
    canonical_url,
    defang,
    mask_phone,
    normalize_email,
    normalize_phone,
    organization_key,
    organization_name,
    registered_domain,
)

MOBILE_E164 = "+919876543210"
MUMBAI_LANDLINE_E164 = "+912223456789"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("+91 98765 43210", MOBILE_E164),
        ("+91-98765-43210", MOBILE_E164),
        ("098765-43210", MOBILE_E164),
        ("9876543210", MOBILE_E164),
        ("919876543210", MOBILE_E164),
        ("0091 98765 43210", MOBILE_E164),
        ("(+91) 98765 43210", MOBILE_E164),
        ("९८७६५४३२१०", MOBILE_E164),  # Devanagari digits
        ("+91-22-2345-6789", MUMBAI_LANDLINE_E164),
        ("(022) 2345 6789", MUMBAI_LANDLINE_E164),
        ("+1 650 253 0000", "+16502530000"),
    ],
)
def test_normalize_phone_to_e164(raw: str, expected: str) -> None:
    assert normalize_phone(raw) == expected


@pytest.mark.parametrize(
    "raw", ["12345", "not a phone", "", "+91 98765 4321", "+91 98765 432109", "98765"]
)
def test_normalize_phone_rejects_invalid(raw: str) -> None:
    assert normalize_phone(raw) is None


def test_normalize_phone_uses_given_region() -> None:
    assert normalize_phone("(650) 253-0000", region="US") == "+16502530000"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  Support@Example.IN ", "support@example.in"),
        ("mailto:Refunds@Bank-Help.com", "refunds@bank-help.com"),
    ],
)
def test_normalize_email(raw: str, expected: str) -> None:
    assert normalize_email(raw) == expected


@pytest.mark.parametrize("raw", ["no-at-sign.com", "a@b", "two@@example.com", "sp ace@example.com"])
def test_normalize_email_rejects_malformed(raw: str) -> None:
    assert normalize_email(raw) is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("HTTPS://Login.SBI.co.in:443/KYC?id=7#top", "https://login.sbi.co.in/KYC?id=7"),
        ("example.com", "http://example.com/"),
        ("hxxps://evil[.]example(.)com/pay", "https://evil.example.com/pay"),
        ("http://example.com:8080", "http://example.com:8080/"),
        ("http://user@example.com/", "http://user@example.com/"),
        ("https://пример.рф/", "https://xn--e1afmkfd.xn--p1ai/"),
        ("http://192.168.1.10/login", "http://192.168.1.10/login"),
    ],
)
def test_canonical_url(raw: str, expected: str) -> None:
    assert canonical_url(raw) == expected


@pytest.mark.parametrize("raw", ["", "http://", "http://example.com:99999/"])
def test_canonical_url_rejects_unusable(raw: str) -> None:
    assert canonical_url(raw) is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://login.sbi.co.in/kyc", "sbi.co.in"),
        ("a.b.example.com", "example.com"),
        ("hxxp://secure-update[.]example[.]org", "example.org"),
        ("WWW.Example.COM", "example.com"),
    ],
)
def test_registered_domain(raw: str, expected: str) -> None:
    assert registered_domain(raw) == expected


@pytest.mark.parametrize("raw", ["http://192.168.1.10/", "localhost", "http://[::1]/"])
def test_registered_domain_is_none_for_ips_and_bare_hosts(raw: str) -> None:
    assert registered_domain(raw) is None


def test_display_forms_for_overviews() -> None:
    assert defang("http://technova-careers.in/apply") == "hxxp://technova-careers[.]in/apply"
    assert defang("technova-careers.in") == "technova-careers[.]in"
    assert mask_phone("+91 98765 43210") == "+91 98••• ••210"
    assert mask_phone("+919876543210") == "+91 98••• ••210"


def test_hosts_with_spaces_or_without_a_dot_are_not_urls() -> None:
    assert canonical_url("not a url") is None
    assert canonical_url("http://a b.com") is None
    assert canonical_url("localhost") is None
    assert canonical_url("1.2.3.4/x") == "http://1.2.3.4/x"


def test_organization_names_are_cleaned_and_compared_case_insensitively() -> None:
    assert organization_name("  TechNova   Solutions Pvt Ltd. ") == "TechNova Solutions Pvt Ltd"
    assert organization_name("Acme, Inc.!") == "Acme, Inc"
    assert organization_key("TechNova Solutions Pvt Ltd.") == organization_key(
        "technova solutions  pvt ltd"
    )
