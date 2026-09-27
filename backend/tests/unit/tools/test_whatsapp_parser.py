"""WhatsApp export parsing on synthetic chats (all names, numbers and IDs are fake)."""

from datetime import UTC, datetime, timedelta, timezone

from app.tools.whatsapp_parser import parse

IST = timezone(timedelta(hours=5, minutes=30))

ANDROID_24H_HINGLISH = (
    "12/09/2026, 10:02 - Messages and calls are end-to-end encrypted. No one outside of this "
    "chat, not even WhatsApp, can read or listen to them. Tap to learn more.\n"
    "12/09/2026, 10:15 - HR Priya: Hello dear, aapka resume shortlist hua hai TechNova ke liye.\n"
    "12/09/2026, 10:16 - HR Priya: Part-time work from home job hai.\n"
    "Daily 3000 se 8000 tak kamao.\n"
    "Interview waived.\n"
    "12/09/2026, 10:20 - Rahul: Kya karna hoga?\n"
    "12/09/2026, 10:21 - HR Priya: <Media omitted>\n"
    "13/09/2026, 09:05 - HR Priya: Registration fee 1999 turant bhejo UPI hr.technova@okaxis pe\n"
    "13/09/2026, 09:07 - Rahul: This message was deleted\n"
    "13/09/2026, 21:30 - HR Priya: आज ही जमा "
    "करें\n"
)

# US export: month first (13 cannot be a month), 12-hour times with a narrow no-break space.
ANDROID_12H_MONTH_FIRST = (
    "9/13/26, 9:05\u202fAM - Recruiter: Congratulations, you are selected\n"
    "9/13/26, 12:40\u202fPM - Recruiter: Pay the fee within 24 hours\n"
    "9/13/26, 12:05\u202fAM - Recruiter: Last reminder\n"
)

IOS = (
    "[12/09/26, 10:15:32 AM] \u200eHR Priya: Hello\n"
    "[12/09/26, 10:16:01 AM] HR Priya: \u200eimage omitted\n"
    "[12/09/26, 1:05:00 PM] Rahul: Theek hai\n"
    "par pehle company ka naam batao\n"
    "\u200e[12/09/26, 1:06:00 PM] HR Priya: \u200e<attached: 00000012-PHOTO-2026-09-12.jpg>\n"
    "[12/09/26, 1:07:00 PM] Priya added Rahul\n"
)


def test_android_24h_hinglish_with_multiline_media_deleted_and_hindi() -> None:
    chat = parse(ANDROID_24H_HINGLISH)

    assert chat is not None
    assert (chat.format, chat.day_first, chat.system_lines) == ("whatsapp_android", True, 1)
    assert chat.participants == ["HR Priya", "Rahul"]
    assert len(chat.messages) == 7
    first, multiline = chat.messages[0], chat.messages[1]
    assert first.timestamp == datetime(2026, 9, 12, 10, 15, tzinfo=IST)
    assert first.line == 2
    assert multiline.text == (
        "Part-time work from home job hai.\nDaily 3000 se 8000 tak kamao.\nInterview waived."
    )
    assert [m.media for m in chat.messages] == [
        None,
        None,
        None,
        "media",
        None,
        "deleted",
        None,
    ]
    assert chat.messages[-1].timestamp == datetime(2026, 9, 13, 21, 30, tzinfo=IST)
    assert chat.messages[-1].text.startswith("आज")


def test_android_12h_times_and_month_first_dates() -> None:
    chat = parse(ANDROID_12H_MONTH_FIRST)

    assert chat is not None
    assert chat.day_first is False
    assert [m.timestamp.strftime("%Y-%m-%d %H:%M") for m in chat.messages] == [
        "2026-09-13 09:05",
        "2026-09-13 12:40",  # 12 PM is noon
        "2026-09-13 00:05",  # 12 AM is midnight
    ]


def test_ios_export_with_direction_marks_attachments_and_group_events() -> None:
    chat = parse(IOS)

    assert chat is not None
    assert (chat.format, chat.day_first, chat.system_lines) == ("whatsapp_ios", True, 1)
    assert chat.participants == ["HR Priya", "Rahul"]
    assert chat.messages[0].timestamp == datetime(2026, 9, 12, 10, 15, 32, tzinfo=IST)
    assert chat.messages[1].media == "image"
    assert chat.messages[2].text == "Theek hai\npar pehle company ka naam batao"
    assert chat.messages[2].timestamp.hour == 13
    assert chat.messages[3].media == "attachment"


def test_the_utc_offset_is_configurable() -> None:
    chat = parse(IOS, utc_offset_minutes=0)

    assert chat is not None
    assert chat.messages[0].timestamp == datetime(2026, 9, 12, 10, 15, 32, tzinfo=UTC)


def test_ordinary_text_is_not_a_chat_export() -> None:
    assert parse("Aapka KYC pending hai. Turant 9876543210 par call karo.") is None
    assert parse("12/09/2026, 10:15 - HR Priya: only one header line") is None
