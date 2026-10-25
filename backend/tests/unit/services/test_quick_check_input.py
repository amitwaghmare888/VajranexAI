"""Quick Check treats the input as a URL item only when the whole input is one link."""

import pytest

from app.services.quick_check_service import single_url


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("https://sbi-kyc-update.in/login", "https://sbi-kyc-update.in/login"),
        ("  hxxp://sbi-kyc-update[.]in/login\n", "http://sbi-kyc-update.in/login"),
        ("sbi-kyc-update.in", "http://sbi-kyc-update.in/"),
        ("Update KYC at https://sbi-kyc-update.in/login", None),
        ("Congratulations!", None),
        ("ok.", None),
        ("v1.2", None),
        ("", None),
    ],
)
def test_single_url(text: str, expected: str | None) -> None:
    assert single_url(text) == expected
