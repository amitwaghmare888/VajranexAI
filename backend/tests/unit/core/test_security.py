"""Password hashing, JWT codec and CSRF token signing."""

from datetime import UTC, datetime, timedelta

import pytest

from app.core.security import (
    CsrfTokens,
    InvalidTokenError,
    PasswordHasher,
    TokenClaims,
    TokenCodec,
)

SECRET = "unit-test-secret-" + "k" * 32
NOW = datetime(2026, 9, 24, 12, 0, tzinfo=UTC)


def _claims(**overrides: object) -> TokenClaims:
    values: dict[str, object] = {
        "type": "access",
        "subject": "user-1",
        "workspace_id": "ws-1",
        "token_id": "jti-1",
        "issued_at": int(NOW.timestamp()),
        "expires_at": int((NOW + timedelta(minutes=15)).timestamp()),
        "role": "investigator",
    }
    values.update(overrides)
    return TokenClaims(**values)  # type: ignore[arg-type]


def test_password_hash_is_argon2id_and_verifies() -> None:
    hasher = PasswordHasher()
    encoded = hasher.hash("correct horse battery")

    assert encoded.startswith("$argon2id$")
    assert hasher.verify(encoded, "correct horse battery")
    assert not hasher.verify(encoded, "wrong horse battery")
    assert not hasher.verify("not-a-hash", "correct horse battery")


def test_token_round_trip_and_determinism() -> None:
    codec = TokenCodec(SECRET)
    claims = _claims()

    token = codec.encode(claims)

    assert codec.encode(claims) == token
    assert codec.decode(token, expected_type="access", now=NOW) == claims


def test_expired_token_is_rejected_against_the_given_clock() -> None:
    codec = TokenCodec(SECRET)
    token = codec.encode(_claims())

    with pytest.raises(InvalidTokenError):
        codec.decode(token, expected_type="access", now=NOW + timedelta(minutes=15))


@pytest.mark.parametrize(
    ("token_factory", "expected_type"),
    [
        (lambda: TokenCodec(SECRET).encode(_claims()), "refresh"),
        (lambda: TokenCodec("another-secret-" + "z" * 32).encode(_claims()), "access"),
        (lambda: TokenCodec(SECRET).encode(_claims())[:-3] + "abc", "access"),
        (lambda: "not.a.jwt", "access"),
    ],
    ids=["wrong-type", "wrong-key", "tampered", "garbage"],
)
def test_invalid_tokens_are_rejected(token_factory, expected_type) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(InvalidTokenError):
        TokenCodec(SECRET).decode(token_factory(), expected_type=expected_type, now=NOW)


def test_csrf_tokens_are_signed() -> None:
    csrf = CsrfTokens(SECRET)
    token = csrf.issue()
    nonce, _, signature = token.partition(".")

    assert csrf.is_valid(token)
    assert csrf.issue() != token
    assert not csrf.is_valid(f"{nonce}.{signature[:-1]}x")
    assert not csrf.is_valid(f"other{nonce}.{signature}")
    assert not csrf.is_valid("")
    assert not csrf.is_valid("é.é")
    assert not CsrfTokens("another-secret-" + "z" * 32).is_valid(token)
