"""Case timeline: evidence ordered by its own time, with stage hints per item."""

from tests.integration.conftest import ApiClient, UserFactory
from tests.integration.evidence.test_screenshot_ocr import _screenshot
from tests.integration.evidence.test_upload_api import _case, _files
from tests.pdf_factory import build_pdf
from tests.unit.tools.test_whatsapp_parser import ANDROID_24H_HINGLISH


def test_items_follow_message_and_document_times_then_upload_time(
    api: ApiClient, make_user: UserFactory
) -> None:
    case_id = _case(api, make_user)
    api.post(f"/api/v1/cases/{case_id}/evidence", {"text": "Pay the fee within 24 hours"})
    api.upload(_files(case_id), "chat.txt", ANDROID_24H_HINGLISH.encode())
    offer = build_pdf(["Offer letter"], {"CreationDate": "D:20260912101800+05'30'"})
    api.upload(_files(case_id), "offer.pdf", offer)
    api.upload(_files(case_id), "shot.png", _screenshot())

    items = api.get(f"/api/v1/cases/{case_id}/timeline").json()

    kinds = [item["kind"] for item in items]
    assert kinds[:4] == ["message", "message", "pdf", "message"]  # 10:15, 10:16, 10:18, 10:20
    assert kinds.count("message") == 7
    assert "chat" not in kinds  # shown through its messages
    assert [i["time_source"] for i in items][:3] == ["message", "message", "document"]
    first = items[0]
    assert (first["sender"], first["occurred_at"]) == ("HR Priya", "2026-09-12T04:45:00Z")
    fee = next(i for i in items if i["excerpt"] and i["excerpt"].startswith("Registration fee"))
    assert {h["stage"] for h in fee["stage_hints"]} >= {
        "S2_SOCIAL_ENGINEERING",
        "S7_FINANCIAL_EXPLOITATION",
    }
    deleted = next(i for i in items if i["media"] == "deleted")
    assert deleted["stage_hints"] == []
    # Items without a time of their own come last, in upload order.
    assert [i["time_source"] for i in items[-2:]] == ["added", "added"]
    assert {items[-2]["kind"], items[-1]["kind"]} == {"text", "image"}


def test_timeline_of_another_workspace_is_404(api: ApiClient, make_user: UserFactory) -> None:
    case_id = _case(api, make_user)
    make_user("ravi@example.com")
    api.login("ravi@example.com")

    assert api.get(f"/api/v1/cases/{case_id}/timeline").status_code == 404
