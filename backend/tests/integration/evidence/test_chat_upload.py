"""A WhatsApp export upload becomes a chat with one derived message item per message."""

import hashlib

from sqlmodel import Session, select

from app.repositories.models import ToolRun
from tests.integration.conftest import ApiClient, UserFactory
from tests.integration.evidence.test_upload_api import _case, _files, _wait
from tests.unit.tools.test_whatsapp_parser import ANDROID_24H_HINGLISH


def test_a_whatsapp_export_is_split_into_linked_messages(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    case_id = _case(api, make_user)

    body = api.upload(
        _files(case_id), "WhatsApp Chat with HR Priya.txt", ANDROID_24H_HINGLISH.encode()
    ).json()

    assert (body["kind"], body["derived_count"]) == ("chat", 7)
    assert body["meta"]["origin"] == "whatsapp"
    assert body["meta"]["participants"] == ["HR Priya", "Rahul"]
    assert body["occurred_at"].startswith("2026-09-12T04:45:00")  # 10:15 IST in UTC
    items = api.get(f"/api/v1/cases/{case_id}/evidence").json()
    messages = [item for item in items if item["kind"] == "message"]
    assert len(messages) == 7
    assert {m["parent_evidence_id"] for m in messages} == {body["id"]}
    fee = next(m for m in messages if m["meta"]["index"] == 4)
    assert fee["meta"]["sender"] == "HR Priya"
    assert fee["source_name"] == "HR Priya, message 5"
    text = "Registration fee 1999 turant bhejo UPI hr.technova@okaxis pe"
    assert fee["sha256"] == hashlib.sha256(text.encode()).hexdigest()
    assert fee["occurred_at"].startswith("2026-09-13T03:35:00")
    parser_run = db.exec(select(ToolRun).where(ToolRun.tool == "whatsapp_parser")).one()
    assert parser_run.status == "succeeded"


def test_the_chat_is_analysed_once_as_a_whole(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    case_id = _case(api, make_user)
    api.upload(_files(case_id), "chat.txt", ANDROID_24H_HINGLISH.encode())

    run = api.post(f"/api/v1/cases/{case_id}/investigations").json()

    assert _wait(api, run["id"])["status"] == "succeeded"
    patterns = db.exec(select(ToolRun).where(ToolRun.tool == "scam_patterns")).all()
    assert len(patterns) == 1  # the chat, not each derived message
    report = api.get(f"/api/v1/cases/{case_id}/report").json()
    assert any(c["statement"] == "Message requests a payment or fee" for c in report["claims"])
