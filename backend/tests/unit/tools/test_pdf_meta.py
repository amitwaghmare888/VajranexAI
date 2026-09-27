"""PDF dates and metadata anomaly rules (family "document")."""

from datetime import UTC, datetime, timedelta, timezone

from app.tools.pdf_meta import anomalies, parse_pdf_date

NOW = datetime(2026, 9, 27, tzinfo=UTC)


def test_pdf_dates() -> None:
    ist = timezone(timedelta(hours=5, minutes=30))
    assert parse_pdf_date("D:20260912101500+05'30'") == datetime(2026, 9, 12, 10, 15, tzinfo=ist)
    assert parse_pdf_date("D:20260912") == datetime(2026, 9, 12, tzinfo=UTC)
    assert parse_pdf_date("D:20260912101500Z") == datetime(2026, 9, 12, 10, 15, tzinfo=UTC)
    assert parse_pdf_date("12 Sep 2026") is None
    assert parse_pdf_date(None) is None


def test_altered_dates_and_a_consumer_converter() -> None:
    found = anomalies(
        {
            "Producer": "iLovePDF",
            "Creator": "Microsoft Word",
            "CreationDate": "D:20260912101500+05'30'",
            "ModDate": "D:20260901090000+05'30'",
        },
        NOW,
    )

    assert [(a.name, a.severity, a.confidence, a.field) for a in found] == [
        ("modified_before_created", "MEDIUM", 0.6, "ModDate"),
        ("consumer_tool", "LOW", 0.45, "Producer"),
    ]


def test_late_edits_future_dates_and_stripped_metadata() -> None:
    edited = anomalies(
        {"Producer": "LibreOffice", "CreationDate": "D:20260901", "ModDate": "D:20260911"}, NOW
    )
    future = anomalies({"Producer": "Acrobat", "CreationDate": "D:20270101"}, NOW)
    stripped = anomalies({}, NOW)

    assert [(a.name, a.detail) for a in edited] == [
        ("edited_after_creation", "The document was modified 10 day(s) after it was created.")
    ]
    assert [a.name for a in future] == ["future_creation_date"]
    assert [(a.name, a.confidence) for a in stripped] == [("metadata_removed", 0.35)]


def test_an_ordinary_document_has_no_anomaly() -> None:
    assert anomalies({"Producer": "Adobe PDF Library", "CreationDate": "D:20260912"}, NOW) == []
