"""Identifier extraction: normalised values, no overlapping spans."""

from itertools import pairwise

from app.tools.identifiers import extract_identifiers

TEXT = (
    "HR Priya: WhatsApp +91 98765 43210 ya 9123456789par call karo. "
    "Apply at https://technova-careers.in/apply, or hxxp://pay-verify[.]xyz. "
    "UPI hr.technova@okaxis, mail hr.technova@gmail.com, "
    "account no 123456789012, fee Rs 1,999 ya 500 rupaye."
)


def test_extracts_each_identifier_type_normalised() -> None:
    found = [(i.type, i.value) for i in extract_identifiers(TEXT)]

    assert found == [
        ("Phone", "+919876543210"),
        ("Phone", "+919123456789"),
        ("URL", "https://technova-careers.in/apply"),
        ("URL", "http://pay-verify.xyz/"),
        ("Account", "hr.technova@okaxis"),
        ("Email", "hr.technova@gmail.com"),
        ("Account", "123456789012"),
        ("Transaction", "INR 1999"),
        ("Transaction", "INR 500"),
    ]


def test_raw_spans_are_verbatim_and_do_not_overlap() -> None:
    items = extract_identifiers(TEXT)

    for item in items:
        assert TEXT[item.start : item.end] == item.raw
    for first, second in pairwise(items):
        assert first.end <= second.start


def test_text_without_identifiers() -> None:
    assert extract_identifiers("Kal meeting 11 baje hai.") == []


def test_bare_messaging_and_shortener_links() -> None:
    """Task scams send bare Telegram and shortener links (QA-05)."""
    text = "Join t.me/earnwithlikes now, form at bit.ly/3xYzAb or tasks.vip/join today."

    assert [i.value for i in extract_identifiers(text) if i.type == "URL"] == [
        "http://t.me/earnwithlikes",
        "http://bit.ly/3xYzAb",
        "http://tasks.vip/join",
    ]


def test_a_balance_is_not_a_transaction() -> None:
    """QA-27: a bank alert's "Avl Bal" was listed as a transaction."""
    text = "Rs 1,250.00 debited from A/c XX4321. Avl Bal Rs 23,410.55. Balance: INR 900"

    assert [i.value for i in extract_identifiers(text) if i.type == "Transaction"] == [
        "INR 1250.00"
    ]


def test_masked_account_numbers_are_not_accounts() -> None:
    for text in (
        "debited from your A/c XX4417 on 26-Sep-26",
        "Card ****4417 was used",
        "account xxxx4417 credited",
        "a/c no. XX4417",
    ):
        assert [i for i in extract_identifiers(text) if i.type == "Account"] == [], text
