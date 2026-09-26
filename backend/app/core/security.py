"""Password hashing (argon2), signed JWTs and signed CSRF tokens.

Pure functions and small classes with no web-framework or database dependency. Time always
comes from the caller, so expiry is testable without sleeping.
"""

import base64
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

import jwt
from argon2 import PasswordHasher as _Argon2Hasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

PASSWORD_MIN_LENGTH = 10
PASSWORD_MAX_LENGTH = 128
PASSWORD_POLICY_MESSAGE = (
    f"Password must be {PASSWORD_MIN_LENGTH} to {PASSWORD_MAX_LENGTH} characters long."
)

TokenType = Literal["access", "refresh"]
_JWT_ALGORITHM = "HS256"
_JWT_ISSUER = "vajranex"
_CSRF_PURPOSE = b"vajranex:csrf:v1"
_CSRF_NONCE_BYTES = 32


class InvalidTokenError(Exception):
    """A token is malformed, has a bad signature, the wrong type, or has expired."""


class PasswordHasher:
    """argon2id hashing with the library's recommended parameters."""

    def __init__(self) -> None:
        self._hasher = _Argon2Hasher()
        # Verified against when the account does not exist, so a failed login takes the same
        # time whether or not the email is registered.
        self._dummy_hash = self._hasher.hash(secrets.token_urlsafe(16))

    def hash(self, password: str) -> str:
        """Return an encoded argon2id hash (algorithm, parameters and salt included)."""
        return self._hasher.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        """True when `password` matches; False on mismatch or an unreadable stored hash."""
        try:
            return self._hasher.verify(password_hash, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False

    def burn(self, password: str) -> None:
        """Spend the same time as `verify` for an unknown account; the result is ignored."""
        self.verify(self._dummy_hash, password)


@dataclass(frozen=True, slots=True)
class TokenClaims:
    """Claims VAJRANEX puts in its JWTs.

    `role` is only set on access tokens; `family` only on refresh tokens (rotation chain id).
    `issued_at`/`expires_at` are whole seconds so a token re-signed from stored values is
    byte-identical to the original.
    """

    type: TokenType
    subject: str
    workspace_id: str
    token_id: str
    issued_at: int
    expires_at: int
    role: str | None = None
    family: str | None = None


class TokenCodec:
    """Signs and verifies HS256 JWTs. Expiry is checked against the caller's clock."""

    def __init__(self, secret: str) -> None:
        self._secret = secret

    def encode(self, claims: TokenClaims) -> str:
        """Sign `claims`. Deterministic: the same claims always give the same token string."""
        payload: dict[str, Any] = {
            "iss": _JWT_ISSUER,
            "typ": claims.type,
            "sub": claims.subject,
            "ws": claims.workspace_id,
            "jti": claims.token_id,
            "iat": claims.issued_at,
            "exp": claims.expires_at,
        }
        if claims.role is not None:
            payload["role"] = claims.role
        if claims.family is not None:
            payload["fam"] = claims.family
        return jwt.encode(payload, self._secret, algorithm=_JWT_ALGORITHM)

    def decode(self, token: str, *, expected_type: TokenType, now: datetime) -> TokenClaims:
        """Verify signature, issuer, type and expiry, and return the claims.

        Raises:
            InvalidTokenError: for any problem; callers must not reveal which one to the client.
        """
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=[_JWT_ALGORITHM],
                issuer=_JWT_ISSUER,
                options={
                    # Time claims are checked below against the injected clock, not time.time().
                    "verify_exp": False,
                    "verify_iat": False,
                    "verify_nbf": False,
                    "require": ["iss", "typ", "sub", "ws", "jti", "iat", "exp"],
                },
            )
        except jwt.PyJWTError as exc:
            raise InvalidTokenError(type(exc).__name__) from exc
        if payload["typ"] != expected_type:
            raise InvalidTokenError("wrong token type")
        if int(payload["exp"]) <= int(now.timestamp()):
            raise InvalidTokenError("expired")
        return TokenClaims(
            type=expected_type,
            subject=str(payload["sub"]),
            workspace_id=str(payload["ws"]),
            token_id=str(payload["jti"]),
            issued_at=int(payload["iat"]),
            expires_at=int(payload["exp"]),
            role=payload.get("role"),
            family=payload.get("fam"),
        )


class CsrfTokens:
    """Signed double-submit tokens: `<nonce>.<HMAC(nonce)>`.

    The signature means an attacker who can plant a cookie still cannot mint a valid token.
    """

    def __init__(self, secret: str) -> None:
        self._key = hmac.new(secret.encode(), _CSRF_PURPOSE, hashlib.sha256).digest()

    def issue(self) -> str:
        """Return a fresh token."""
        nonce = secrets.token_urlsafe(_CSRF_NONCE_BYTES)
        return f"{nonce}.{self._sign(nonce)}"

    def is_valid(self, token: str) -> bool:
        """True when `token` has the expected shape and a correct signature."""
        nonce, _, signature = token.partition(".")
        if not nonce or not signature:
            return False
        return hmac.compare_digest(signature.encode(), self._sign(nonce).encode())

    def _sign(self, nonce: str) -> str:
        digest = hmac.new(self._key, nonce.encode(), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
