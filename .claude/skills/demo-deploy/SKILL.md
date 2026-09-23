---
name: demo-deploy
description: Use when preparing the VAJRANEX demo environment, seed data, demo script, backup video, or an optional free public deployment.
---

# Demo and Deployment

## Demo-grade local setup (primary)
- `make demo`: starts all services with `USE_FIXTURES=true`, seeds the demo workspace, 5 golden cases and 150 synthetic cases, and prints the URL and demo login.
- Works fully offline (Laya weights and fixtures cached). Test it with Wi-Fi turned off.
- Demo laptop checklist: models pre-downloaded, Docker images pulled, browser zoom 100 percent, dark theme, notifications off.

## Demo script (8 minutes)
1. Landing page scroll (45 s). 2. Sign in, dashboard (30 s). 3. New case: upload WhatsApp export, screenshot, PDF offer letter, voice note; run investigation and narrate the live timeline (2 min). 4. Graph: show cross-case link and campaign (1 min). 5. Claims: open one CONFIRMED claim's corroboration chain down to the artifact and hash (1 min). 6. Stage bar and predicted next stage with reasons (45 s). 7. Report and complaint-ready pack export (45 s). 8. Evaluation results page: ablation and decision-model comparison (1 min).
Record this as a backup video before the final review.

## Optional free public demo
- Run on one machine and expose with Cloudflare Tunnel (free) for a temporary link, or a free-tier VM (e.g. Oracle Cloud Always Free) with docker compose and Caddy for HTTPS.
- Public demo uses a separate workspace with synthetic data only and sign-ups disabled.
