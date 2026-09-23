---
name: security-hardening
description: Use when touching auth, uploads, file parsing, API endpoints, secrets, CORS/CSP, rate limiting or anything user-facing in VAJRANEX. A fraud-investigation product must itself be secure; examiners will probe this.
---

# Security Hardening

## Auth and access
- Passwords hashed with argon2; JWT access token (15 min) in httpOnly, Secure, SameSite=Lax cookie plus refresh token (7 days) with rotation.
- Roles: `admin`, `investigator`, `viewer`. Every query filtered by `workspace_id`; add a test that a user of workspace A gets 404 for workspace B's case.
- Login rate limit (5 per minute per IP+email) and generic error messages.

## Uploads (evidence is untrusted and possibly malicious)
1. Detect type by magic bytes (python-magic), not extension. Allow-list: txt, pdf, png, jpg, webp, wav, mp3, ogg, opus, m4a, zip (case bundles only).
2. Size limit 20 MB per file, 100 MB per case. Zip bundles: max 200 entries, reject path traversal and compression ratio > 100.
3. Store outside the web root with random names; never serve uploads with their original content-type inline (use `Content-Disposition: attachment`).
4. Parse PDFs and audio in a subprocess with a timeout (e.g. 30 s) so a malformed file cannot hang the API.
5. Never fetch URLs found in evidence from the server except through threat-intel APIs. No server-side "visit the link" (SSRF risk).

## API and web
- CORS allow-list from settings, CSP on the frontend (no inline scripts except hashed), security headers (HSTS in prod, X-Content-Type-Options, Referrer-Policy).
- Rate limiting per user on heavy endpoints (investigate, quick-check) with slowapi.
- Pydantic validation everywhere, max lengths on all strings.
- Render evidence text as text, never as HTML (XSS from scam messages is realistic).

## Secrets and data
- Secrets only in `.env`; `.env.example` has placeholders. gitleaks in pre-commit and CI.
- API keys for integrations are shown masked in Settings and can only be set server-side.
- Data retention setting per workspace; "Delete case" removes files, rows and graph nodes owned only by that case.
- Audit log table: who viewed, exported, deleted or changed what, with timestamp and IP.

## Checklist before the demo
Run OWASP ZAP baseline scan against the local app and fix High/Medium findings; record results in docs/SECURITY.md.
