"""PII masking for English, Hinglish and Hindi evidence text. All identifiers are synthetic."""

import pytest

from app.tools.pii_mask import mask, unmask, unmask_json

HINDI = "आपका खाता 123456789012 बंद हो जाएगा, तुरंत +91 98765 43210 पर कॉल करें। ईमेल: support@example.in"
HINGLISH = "KYC pending hai, turant 98765 43210 par call karo, paise rahul.k@okaxis pe bhejo"


def test_hindi_message() -> None:
    result = mask(HINDI)

    assert result.text == (
        "आपका खाता <ACCOUNT_1> बंद हो जाएगा, तुरंत <PHONE_1> पर कॉल करें। ईमेल: <EMAIL_1>"
    )
    assert result.mapping == {
        "<ACCOUNT_1>": "123456789012",
        "<PHONE_1>": "+91 98765 43210",
        "<EMAIL_1>": "support@example.in",
    }


def test_hinglish_message() -> None:
    result = mask(HINGLISH)

    assert result.text == "KYC pending hai, turant <PHONE_1> par call karo, paise <UPI_1> pe bhejo"
    assert result.mapping == {"<PHONE_1>": "98765 43210", "<UPI_1>": "rahul.k@okaxis"}


@pytest.mark.parametrize(
    ("text", "masked"),
    [
        ("card 4111 1111 1111 1111 now", "card <CARD_1> now"),
        ("card 4111-1111-1111-1111 now", "card <CARD_1> now"),
        ("amex 3782 822463 10005", "amex <CARD_1>"),
        ("aadhaar 2345 6789 0123 do", "aadhaar <AADHAAR_1> do"),
        ("aadhaar 234567890123 do", "aadhaar <AADHAAR_1> do"),
        ("a/c no 00123456789 IFSC SBIN0001234", "a/c no <ACCOUNT_1> IFSC SBIN0001234"),
        ("pay 9876543210@ybl jaldi", "pay <UPI_1> jaldi"),
        ("mail A.B@Gmail.COM today", "mail <EMAIL_1> today"),
        ("landline (022) 2345 6789", "landline <PHONE_1>"),
        ("call 09876543210", "call <PHONE_1>"),
        ("call 919876543210", "call <PHONE_1>"),
        ("call ९८७६५४३२१० abhi", "call <PHONE_1> abhi"),
        ("call 9876543210par", "call <PHONE_1>par"),
        ("कॉल 9876543210पर", "कॉल <PHONE_1>पर"),
        ("ईमेलsupport@example.in", "ईमेल<EMAIL_1>"),
    ],
)
def test_detects_each_kind(text: str, masked: str) -> None:
    assert mask(text).text == masked


def test_luhn_invalid_card_shaped_number_is_masked_as_account() -> None:
    result = mask("card 4111 1111 1111 1112")

    assert result.text == "card <ACCOUNT_1>"


def test_email_is_not_split_into_upi() -> None:
    result = mask("rahul@okaxis.com and rahul@okaxis")

    assert result.text == "<EMAIL_1> and <UPI_1>"


def test_short_numbers_and_amounts_are_kept() -> None:
    text = "Rs 49,999 bhejo, OTP 482913, order 12345678"

    assert mask(text).text == text


def test_same_value_gets_same_placeholder() -> None:
    result = mask("98765 43210 pe call karo. Phir se: 98765 43210")

    assert result.text == "<PHONE_1> pe call karo. Phir se: <PHONE_1>"
    assert result.mapping == {"<PHONE_1>": "98765 43210"}


def test_distinct_values_get_numbered_placeholders() -> None:
    result = mask("a@example.com, b@example.com")

    assert result.text == "<EMAIL_1>, <EMAIL_2>"


def test_existing_placeholder_text_is_not_reused() -> None:
    text = "Reply <PHONE_1> to 98765 43210"

    result = mask(text)

    assert result.text == "Reply <PHONE_1> to <PHONE_2>"
    assert result.mapping == {"<PHONE_2>": "98765 43210"}
    assert unmask(result.text, result.mapping) == text


def test_unmask_leaves_unknown_placeholders() -> None:
    assert unmask("<PHONE_9> and <EMAIL_1>", {"<EMAIL_1>": "a@example.com"}) == (
        "<PHONE_9> and a@example.com"
    )


@pytest.mark.parametrize(
    "text",
    [
        HINDI,
        HINGLISH,
        "Card 4111 1111 1111 1111, aadhaar 2345 6789 0123, a/c 00123456789, upi x9@paytm",
        "कोई पहचान नहीं",
        "",
    ],
)
def test_round_trip_is_exact(text: str) -> None:
    result = mask(text)

    assert unmask(result.text, result.mapping) == text


def test_unmask_json_restores_strings_in_nested_structures() -> None:
    mapping = {"<PHONE_1>": "+91 98765 43210"}
    tree = {"a": ["call <PHONE_1>", 3, None], "b": {"c": "<PHONE_1>", "d": True}}

    assert unmask_json(tree, mapping) == {
        "a": ["call +91 98765 43210", 3, None],
        "b": {"c": "+91 98765 43210", "d": True},
    }
