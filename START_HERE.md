# VAJRANEX AI: Master Checklist

Status: KAVACH permission received. Save the author's reply (screenshot or email) in a private team folder and mention it in docs/ATTRIBUTION.md. Do not commit the screenshot publicly.

## Phase A: Setup (Day 1)
1. Every member installs: Git, Python 3.11, uv (`pip install uv`), Node 20 LTS, pnpm (`npm i -g pnpm`), Docker Desktop (Windows: WSL2), Google Antigravity, ffmpeg, Tesseract (with Hindi data). Check each with its `--version`.
2. Create a PRIVATE GitHub repo `vajranex`; add teammates; protect `main` (PR + passing CI required).
3. Locally:
```
git clone https://github.com/<you>/vajranex.git && cd vajranex
git clone https://github.com/shlokkokk/kavach.git legacy_kavach
rm -rf legacy_kavach/.git          # PowerShell: Remove-Item -Recurse -Force legacy_kavach\.git
printf "legacy_kavach/\n.env\n" >> .gitignore
```
   With permission you may adapt the code, but keep the original out of the repo so your repo contains only your work plus clearly credited ports.
4. Unzip the kit and copy everything into the root (`.agents/`, `.github/`, `docs/`, `.pre-commit-config.yaml`, `README.md`, `ROADMAP.md`, `START_HERE.md`). Then `uv tool install pre-commit && pre-commit install`. Commit and push.
5. Open the `vajranex` folder in Antigravity. Ask: "List the skills, rules and workflows in this workspace." Expect 22 skills and 4 workflows.

## Phase B: Accounts and keys (Day 1, in parallel)
6. OmniRoute: `docker run -d --name omniroute -p 20128:20128 --restart unless-stopped diegosouzapw/omniroute`, open http://localhost:20128, add free keys (Groq, Google AI Studio, Cerebras, OpenRouter), create combos `vx-extract` and `vx-narrate`, create an OmniRoute API key, test with a chat completion call.
7. Threat intel keys: VirusTotal, Google Safe Browsing, URLhaus (abuse.ch), AbuseIPDB, IPQualityScore.
8. Hugging Face account (to download Laya and datasets); Google Colab for fine-tuning.
9. Stitch: design Landing, Sign in, Dashboard, Cases, Case Overview, Graph, Claims, Report, Quick Check, Settings, Campaigns, Entity profile. Connect Stitch MCP in Antigravity and generate docs/DESIGN.md.

## Phase C: Data (Days 1 to 3, Member C)
10. Download EMSCAD, UCI SMS Spam, PhishTank/OpenPhish + Tranco sample, ASVspoof 2019 LA subset into data/public (gitignored). Record licenses in docs/ATTRIBUTION.md.
11. Write 50 Hinglish/Hindi scam and 20 benign messages by hand, and 5 golden cases with expected claims, stage and top-2 prediction.

## Phase D: Build with Antigravity (one conversation per prompt, Planning mode, review the plan before approving)
Sprint 0
- P1 "Read START_HERE.md, ROADMAP.md and skills engineering-standards, vajranex-architecture, premium-saas-ui. Scaffold the monorepo: backend (uv, FastAPI app factory, settings, structlog, error handlers, health routes, Alembic), frontend (pnpm, Vite React TS strict, Tailwind, shadcn/ui, feature-sliced folders, app shell with sidebar, top bar, command palette), docker-compose (neo4j), Makefile (dev, test, lint, fmt, migrate, seed, demo, eval), import-linter contracts, .env.example. No business logic. Show the plan first."
- P2 "Implement core/schemas.py, hashing, normalize, pii_mask, provenance models and repositories with migrations and tests. Run /verify."
- P3 "Implement auth, roles, workspaces, audit log per security-hardening, with Sign in/Sign up pages per premium-saas-ui. Run /verify."
- P4 "Implement infra/llm per free-tier-llm and decide/ with the Laya backend and rules backend per jev-decision-layer. Run /verify."
Sprint 1
- P5 "Build the Sprint 1 vertical slice end to end per ROADMAP.md, with investigation jobs and SSE per reliability-jobs."
Sprint 2 onward: follow ROADMAP.md; start each feature with "/new-agent" or "Read skill X and implement Y", finish each with /verify and a PR.

## Phase E: Team rhythm
- Member A: backend core, ingestion, agents, orchestrator, jobs. Member B: KG, corroboration, stages, prediction, campaigns, decision-layer calibration. Member C: UI, landing page, data, evaluation, documentation.
- Daily 10-minute sync; `main` always passes CI; `make demo` always works.
- Update docs/ARCHITECTURE.md and docs/REPORT_NOTES.md at the end of every sprint (it saves a week at report time).
