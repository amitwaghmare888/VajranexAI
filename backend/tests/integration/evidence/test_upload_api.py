"""Evidence file uploads: magic-byte types, limits, hashing, dedupe, storage, download, audit."""

import hashlib
import io
import time
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlmodel import Session, select

from app.core.config import Settings
from app.main import create_app
from app.repositories.models import AuditLogEntry, Evidence, ToolRun
from tests.conftest import FakeClock
from tests.integration.conftest import ApiClient, UserFactory
from tests.pdf_factory import build_pdf

TEXT = b"Registration fee 1999 bhejo, WhatsApp pe baat karo.\n"
MEGABYTE = 1024 * 1024


def _png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (32, 16), "white").save(buffer, format="PNG")
    return buffer.getvalue()


def _case(api: ApiClient, make_user: UserFactory, email: str = "asha@example.com") -> str:
    make_user(email)
    api.login(email)
    case_id: str = api.post("/api/v1/cases", {"title": "Uploads"}).json()["id"]
    return case_id


def _files(case_id: str) -> str:
    return f"/api/v1/cases/{case_id}/evidence/files"


def test_a_text_file_is_hashed_stored_decoded_and_audited(
    api: ApiClient, make_user: UserFactory, db: Session, settings: Settings
) -> None:
    case_id = _case(api, make_user)

    response = api.upload(_files(case_id), "chat.txt", TEXT)

    assert response.status_code == 201
    body = response.json()
    digest = hashlib.sha256(TEXT).hexdigest()
    assert (body["kind"], body["sha256"], body["size_bytes"]) == ("text", digest, len(TEXT))
    assert (body["mime_type"], body["has_file"], body["duplicate"]) == ("text/plain", True, False)
    row = db.get(Evidence, body["id"])
    assert row is not None
    assert row.content_text == TEXT.decode()
    stored = settings.upload_dir / row.workspace_id / case_id / f"{digest}.txt"
    assert stored.read_bytes() == TEXT
    audit = db.exec(select(AuditLogEntry).where(AuditLogEntry.target_id == body["id"])).one()
    assert (audit.action, audit.detail_json["sha256"]) == ("create", digest)


def test_the_same_file_twice_returns_the_existing_item(
    api: ApiClient, make_user: UserFactory
) -> None:
    case_id = _case(api, make_user)
    first = api.upload(_files(case_id), "a.txt", TEXT).json()

    again = api.upload(_files(case_id), "renamed.txt", TEXT)

    assert again.status_code == 200
    assert (again.json()["id"], again.json()["duplicate"]) == (first["id"], True)
    assert len(api.get(f"/api/v1/cases/{case_id}/evidence").json()) == 1


def test_type_comes_from_content_and_images_are_probed_in_a_child_process(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    case_id = _case(api, make_user)

    image = api.upload(_files(case_id), "screenshot.txt", _png()).json()  # the name lies

    assert (image["kind"], image["mime_type"]) == ("image", "image/png")
    assert image["meta"]["probe"] == {"width": 32, "height": 16, "format": "PNG"}
    probe = db.exec(select(ToolRun).where(ToolRun.tool == "file_probe")).one()
    assert (probe.evidence_id, probe.status, probe.investigation_run_id) == (
        image["id"],
        "succeeded",
        None,
    )


def test_a_corrupt_pdf_is_kept_with_its_parse_error(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    case_id = _case(api, make_user)

    body = api.upload(_files(case_id), "offer.pdf", b"%PDF-1.4\nnot really a pdf").json()

    assert body["kind"] == "pdf"
    assert "error" in body["meta"]["probe"]
    probe = db.exec(select(ToolRun).where(ToolRun.tool == "file_probe")).one()
    assert probe.status == "failed"


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("setup.exe", b"MZ\x90\x00\x03\x00\x00\x00" + bytes(range(256)) * 4),
        ("archive.zip", b"PK\x03\x04" + bytes(200)),
        ("empty.txt", b""),
        ("latin1.txt", "caf\xe9 d\xe9j\xe0 vu".encode("latin-1")),
    ],
)
def test_types_outside_the_allow_list_are_rejected(
    api: ApiClient, make_user: UserFactory, name: str, data: bytes
) -> None:
    case_id = _case(api, make_user)

    response = api.upload(_files(case_id), name, data)

    assert response.status_code == 415
    assert response.json()["code"] == "unsupported_file_type"
    assert api.get(f"/api/v1/cases/{case_id}/evidence").json() == []


def test_a_path_in_the_file_name_never_reaches_the_disk_path(
    api: ApiClient, make_user: UserFactory, db: Session, settings: Settings
) -> None:
    case_id = _case(api, make_user)

    body = api.upload(_files(case_id), "..\\..\\../../etc/evil.txt", TEXT).json()

    assert body["source_name"] == "evil.txt"
    row = db.get(Evidence, body["id"])
    assert row is not None
    assert row.storage_path is not None
    assert ".." not in row.storage_path
    assert (settings.upload_dir / row.storage_path).resolve().is_relative_to(settings.upload_dir)


@pytest.fixture
def small_client(settings: Settings, clock: FakeClock) -> Iterator[TestClient]:
    small = settings.model_copy(update={"max_upload_mb": 1, "max_case_upload_mb": 2})
    with TestClient(create_app(small, clock=clock)) as client:
        yield client


def test_file_and_case_size_limits(
    small_client: TestClient, make_user: UserFactory, db: Session
) -> None:
    api = ApiClient(small_client)
    case_id = _case(api, make_user)

    too_big = api.upload(_files(case_id), "big.txt", b"a" * (MEGABYTE + 1))
    first = api.upload(_files(case_id), "one.txt", b"b" * (MEGABYTE - 10))
    second = api.upload(_files(case_id), "two.txt", b"c" * (MEGABYTE - 10))
    third = api.upload(_files(case_id), "three.txt", b"d" * 100)

    assert (too_big.status_code, too_big.json()["code"]) == (413, "file_too_large")
    assert (first.status_code, second.status_code) == (201, 201)
    assert third.status_code == 413
    assert "at most 2 MB" in third.json()["detail"]


def test_download_is_an_audited_attachment_never_inline(
    api: ApiClient, make_user: UserFactory, db: Session
) -> None:
    case_id = _case(api, make_user)
    payload = b"<script>alert(1)</script>"
    body = api.upload(_files(case_id), "offer.txt", payload).json()

    response = api.get(f"/api/v1/cases/{case_id}/evidence/{body['id']}/file")

    assert response.status_code == 200
    assert response.content == payload
    assert response.headers["content-type"] == "application/octet-stream"
    assert response.headers["content-disposition"].startswith("attachment;")
    assert response.headers["x-content-type-options"] == "nosniff"
    actions = db.exec(
        select(AuditLogEntry.action).where(AuditLogEntry.target_id == body["id"])
    ).all()
    assert sorted(actions) == ["create", "export"]


def test_roles_csrf_and_workspaces(api: ApiClient, make_user: UserFactory) -> None:
    case_id = _case(api, make_user)
    item = api.upload(_files(case_id), "a.txt", TEXT).json()

    no_csrf = api.http.post(_files(case_id), files={"file": ("a.txt", TEXT)})
    make_user("ravi@example.com")
    api.login("ravi@example.com")
    foreign_upload = api.upload(_files(case_id), "b.txt", TEXT)
    foreign_download = api.get(f"/api/v1/cases/{case_id}/evidence/{item['id']}/file")
    viewer = make_user("vik@example.com", role="viewer")
    api.login(viewer.email)
    viewer_upload = api.upload(_files(case_id), "c.txt", TEXT)

    assert no_csrf.status_code == 403
    assert (foreign_upload.status_code, foreign_download.status_code) == (404, 404)
    assert viewer_upload.status_code == 403


def _wait(api: ApiClient, run_id: str) -> dict[str, Any]:
    for _ in range(200):
        run: dict[str, Any] = api.get(f"/api/v1/investigations/{run_id}").json()
        if run["status"] in ("succeeded", "failed"):
            return run
        time.sleep(0.05)
    raise AssertionError("run did not finish")


def test_tampering_with_a_stored_file_fails_the_ingest(
    api: ApiClient, make_user: UserFactory, db: Session, settings: Settings
) -> None:
    case_id = _case(api, make_user)
    body = api.upload(_files(case_id), "a.txt", TEXT).json()
    row = db.get(Evidence, body["id"])
    assert row is not None
    assert row.storage_path is not None
    (settings.upload_dir / row.storage_path).write_bytes(b"changed")

    run = api.post(f"/api/v1/cases/{case_id}/investigations").json()

    assert _wait(api, run["id"])["status"] == "failed"
    events = api.http.get(f"/api/v1/investigations/{run['id']}/events").text
    assert "does not match its SHA-256" in events


def test_a_pdf_is_dated_by_its_creation_date(api: ApiClient, make_user: UserFactory) -> None:
    case_id = _case(api, make_user)
    pdf = build_pdf(["Offer letter"], {"CreationDate": "D:20260912101500+05'30'"})

    body = api.upload(_files(case_id), "offer.pdf", pdf).json()

    assert body["meta"]["probe"]["pages"] == 1
    assert body["occurred_at"] == "2026-09-12T04:45:00Z"


def test_a_url_list_becomes_one_item_per_canonical_url(
    api: ApiClient, make_user: UserFactory
) -> None:
    case_id = _case(api, make_user)
    lines = ["hxxp://technova-careers[.]in/apply", "HTTP://TechNova-Careers.in/apply", "bit.ly/x1"]

    first = api.post(f"/api/v1/cases/{case_id}/evidence/urls", {"urls": lines})
    again = api.post(f"/api/v1/cases/{case_id}/evidence/urls", {"urls": ["bit.ly/x1"]})
    junk = api.post(f"/api/v1/cases/{case_id}/evidence/urls", {"urls": ["not a url"]})

    assert first.status_code == 201
    assert [(i["kind"], i["source_name"]) for i in first.json()] == [
        ("url", "http://technova-careers.in/apply"),
        ("url", "http://bit.ly/x1"),
    ]
    assert again.json()[0]["duplicate"] is True
    assert junk.status_code == 422


def test_a_storage_failure_is_a_clear_503_not_a_crash(
    api: ApiClient, make_user: UserFactory, settings: Settings
) -> None:
    case_id = _case(api, make_user)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    blocker = settings.upload_dir / _workspace_dir(api)
    blocker.write_bytes(b"a file where the workspace folder should be")

    response = api.upload(_files(case_id), "a.txt", TEXT)

    assert (response.status_code, response.json()["code"]) == (503, "storage_unavailable")


def _workspace_dir(api: ApiClient) -> str:
    workspace_id: str = api.get("/api/v1/auth/me").json()["workspace"]["id"]
    return workspace_id
