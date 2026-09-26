"""Refresh-token rotation, reuse detection and the concurrent-refresh grace window."""

from httpx2 import Response
from sqlmodel import Session, select

from app.repositories.models import AuditLogEntry, RefreshToken
from tests.conftest import FakeClock
from tests.integration.auth.conftest import ApiClient, UserFactory


def _signed_in(api: ApiClient, make_user: UserFactory) -> str:
    make_user("ravi@example.com")
    api.login("ravi@example.com")
    token = api.cookie("vx_refresh")
    assert token is not None
    return token


def _issued_refresh(response: Response) -> str:
    raw = next(c for c in response.headers.get_list("set-cookie") if c.startswith("vx_refresh="))
    return raw.split(";", 1)[0].removeprefix("vx_refresh=").strip('"')


def test_refresh_rotates_the_refresh_token(
    api: ApiClient, make_user: UserFactory, clock: FakeClock
) -> None:
    first = _signed_in(api, make_user)
    clock.advance(seconds=1)

    response = api.refresh_with(first)

    assert response.status_code == 200
    assert _issued_refresh(response) != first


def test_reusing_a_rotated_token_after_the_grace_window_revokes_the_family(
    api: ApiClient, make_user: UserFactory, clock: FakeClock, db: Session
) -> None:
    stolen = _signed_in(api, make_user)
    successor = _issued_refresh(api.refresh_with(stolen))

    clock.advance(seconds=11)
    replay = api.refresh_with(stolen)

    assert replay.status_code == 401
    # The legitimate holder's newer token is dead too: the whole family is revoked.
    assert api.refresh_with(successor).status_code == 401
    assert all(token.revoked_at is not None for token in db.exec(select(RefreshToken)))
    reuse = db.exec(select(AuditLogEntry).where(AuditLogEntry.action == "token_reuse")).all()
    assert len(reuse) == 1


def test_previous_token_within_grace_window_gets_the_same_successor(
    api: ApiClient, make_user: UserFactory, clock: FakeClock, db: Session
) -> None:
    previous = _signed_in(api, make_user)
    successor = _issued_refresh(api.refresh_with(previous))

    clock.advance(seconds=9)
    second_tab = api.refresh_with(previous)

    assert second_tab.status_code == 200
    assert _issued_refresh(second_tab) == successor
    assert all(token.revoked_at is None for token in db.exec(select(RefreshToken)))
    # The shared successor keeps working and rotates normally.
    assert api.refresh_with(successor).status_code == 200


def test_grace_window_covers_only_the_immediately_previous_token(
    api: ApiClient, make_user: UserFactory, clock: FakeClock
) -> None:
    oldest = _signed_in(api, make_user)
    middle = _issued_refresh(api.refresh_with(oldest))
    clock.advance(seconds=1)
    newest = _issued_refresh(api.refresh_with(middle))

    # `oldest` is still within 10 s, but its successor (`middle`) has itself been rotated.
    assert api.refresh_with(oldest).status_code == 401
    assert api.refresh_with(newest).status_code == 401


def test_tampered_refresh_token_is_rejected_without_revoking(
    api: ApiClient, make_user: UserFactory
) -> None:
    token = _signed_in(api, make_user)

    assert api.refresh_with(token[:-2] + "xx").status_code == 401
    assert api.refresh_with(token).status_code == 200
