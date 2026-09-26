# ADR 0002: Cookie-based JWT sessions with rotating refresh tokens and CSRF tokens

Status: accepted
Date: 2026-09-24

## Context
VAJRANEX holds fraud evidence, so the product itself must resist common web attacks, including cross-site scripting (XSS), cross-site request forgery (CSRF), stolen sessions and credential stuffing. The frontend is a single-page app served from the same origin as the API (Vite proxy in development). The app must work offline, with zero API keys, on one laptop at the demo.

## Decision
1. **Session cookies.** The API issues HS256 JWTs in httpOnly, SameSite=Lax cookies that are Secure in production:
   - `vx_access`: 15 minutes, `Path=/api`.
   - `vx_refresh`: 7 days, `Path=/api/v1/auth`.

   Response bodies never contain tokens.
2. **Refresh rotation.** Refresh tokens are single-use and are recorded in `refresh_tokens` by `jti`. Each refresh marks the old token used and issues a successor in the same family, using a conditional `UPDATE` so two concurrent refreshes cannot both win. The response depends on when a used token comes back:
   - **Within 10 seconds, and its successor is unused:** the caller gets the same successor. This covers parallel tabs; the successor is re-signed from stored values, which yields the identical token.
   - **Any other time:** the whole family is revoked and a `token_reuse` audit row is written.
3. **CSRF.** Signed double-submit tokens:
   - `GET /api/v1/auth/csrf` returns `<nonce>.<HMAC>` in the body and sets it as the httpOnly `vx_csrf` cookie.
   - Every POST, PUT, PATCH and DELETE under `/api/` must echo it in `X-CSRF-Token`, including sign-in and sign-up (which stops login CSRF). Otherwise the response is 403 `csrf_failed`.
   - The frontend keeps the token in memory. It refreshes the session once, single-flight, when a request gets a 401.
4. **Signing key.** `JWT_SECRET` is required in production, where the app refuses to start without it. In development and test, a key is generated once and persisted to `backend/var/.secret_key` (gitignored, created exclusively with mode 0600), so restarts and `--reload` keep sessions valid.
5. **Credential handling.**
   - Passwords are hashed with argon2id (argon2-cffi). The policy is 10 to 128 characters, with the same message in the backend DTO and the zod schema.
   - Sign-in is limited to 5 attempts per minute per IP and email, and sign-up to 5 per minute per IP, using an in-memory sliding window.
   - Every failure returns a generic message, and a dummy hash check makes response timing the same for unknown emails.

## Alternatives considered
- **Bearer tokens in `localStorage`:** any XSS could read them, and scam messages we render are attacker-controlled text.
- **Server-side sessions only (opaque session id):** simpler to revoke, but a database lookup on every request for no gain at this scale. The access JWT is still checked against the `users` row for `is_active` and the current role.
- **Opaque refresh tokens:** equally secure. We chose JWTs with a database-backed `jti` so both tokens share one codec.
- **SameSite=Strict or custom-header-only CSRF defence:** Strict breaks arriving from a link (for example, a case URL shared in chat). A header alone does not protect form posts from browsers with older SameSite handling.
- **slowapi for the login limit:** its key function only sees the request, not the parsed email, so an IP plus email key would require reading the body twice.

## Consequences
- **Revocation is not instant.** Access tokens stay valid for up to 15 minutes after a family is revoked. User deactivation and role changes, however, apply on the next request, because the user row is re-read each time.
- **Rate limits are per process.** Several workers or hosts would need a shared store such as Redis, and the limits reset on restart.
- **CSRF tokens are not bound to a session.** An attacker able to set cookies on our domain (via a compromised subdomain) could plant their own valid token pair. This is acceptable for a single-origin deployment; binding tokens to the session is the upgrade path.
- **Proxy headers are not trusted.** The client IP is the direct peer, so behind a reverse proxy every request would share one rate-limit key until trusted proxy handling is configured.
