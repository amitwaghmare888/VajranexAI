# VAJRANEX AI

A multi-agent knowledge graph framework for the early detection and prediction of multi-stage cyber fraud.

Monorepo layout:

| Path | What it is |
|---|---|
| `backend/` | FastAPI API (Python 3.11, uv), SQLite provenance store with Alembic, domain modules |
| `frontend/` | React 19 + Vite + TypeScript investigation console (pnpm) |
| `docker-compose.yml` | Neo4j 5 Community for the knowledge graph |
| `justfile` | All developer commands |
| `docs/` | Architecture (`docs/ARCHITECTURE.md`), ADRs, attribution |
| `.agents/`, `.claude/` | Project rules, skills and workflows for the coding agents |

Start with `START_HERE.md` (team setup) and `ROADMAP.md` (sprint plan).

## Prerequisites (Windows 11, PowerShell)

Install once, then open a new PowerShell window so `PATH` updates apply:

```powershell
winget install --id Git.Git
winget install --id astral-sh.uv          # Python manager; installs Python 3.11 for you
winget install --id Casey.Just
winget install --id Schniz.fnm            # Node version manager (reads .nvmrc)
winget install --id Docker.DockerDesktop  # uses WSL2; start Docker Desktop once after install
```

Node 22 LTS and pnpm:

```powershell
fnm env --use-on-cd | Out-String | Invoke-Expression   # add this line to your $PROFILE too
fnm install 22
fnm use 22
npm install --global pnpm
```

Check everything:

```powershell
git --version; uv --version; just --version; node --version; pnpm --version; docker --version
```

`node --version` must print `v22.x`. uv downloads Python 3.11 automatically (pinned in `backend/.python-version`).

## First-time setup

```powershell
git clone <repo-url> vajranex
Set-Location vajranex
Copy-Item .env.example .env      # then edit NEO4J_PASSWORD (min 8 characters)
just install                     # backend venv + frontend and root node_modules
just migrate                     # create/upgrade the SQLite provenance database
just neo4j                       # optional for now: start Neo4j in Docker
```

## Run

```powershell
just dev
```

Starts both servers in one terminal (Ctrl+C stops both):

| URL | What |
|---|---|
| http://localhost:5173 | Web app (Vite dev server; proxies `/api` and `/health` to the backend) |
| http://localhost:8000/health/live | Liveness probe |
| http://localhost:8000/health/ready | Readiness probe (503 if the database is unreachable) |
| http://localhost:8000/docs | OpenAPI docs for `/api/v1` |
| http://localhost:7474 | Neo4j Browser (after `just neo4j`) |

Run them separately with `just backend` and `just frontend`. Press Ctrl+K in the app for the command palette and Ctrl+B to collapse the sidebar.

## Commands

| Command | Does |
|---|---|
| `just dev` | Backend and frontend together |
| `just backend` / `just frontend` | One server |
| `just test` | pytest (with coverage) and Vitest |
| `just lint` | ruff, ruff format check, mypy (strict), import-linter, ESLint, tsc, Prettier check |
| `just fmt` | Auto-format backend and frontend |
| `just migrate` | `alembic upgrade head` |
| `just gen-api` | Regenerate frontend API types from the backend OpenAPI schema |
| `just neo4j` | Start Neo4j in Docker |
| `just install` | Install all dependencies |
| `just seed` / `just demo` / `just eval` | Stubs until Sprints 1, 4 and 5 |

New migration: `uv --directory backend run alembic revision --autogenerate -m "describe change"`.

## Configuration

All settings live in `.env` at the repo root and are documented in `.env.example`. The backend, docker compose and the Vite dev server read the same file. `.env` is gitignored; never commit secrets. The app is designed to run with zero API keys (offline mode).

## Troubleshooting (Windows)

- **`just` recipes fail with "running scripts is disabled"**: run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.
- **Port already in use**: change `API_PORT` in `.env`, or stop the other process (`Get-NetTCPConnection -LocalPort 8000`).
- **`docker compose` says NEO4J_PASSWORD is missing**: create `.env` from `.env.example` first.
- **Changed Neo4j credentials are ignored**: they only apply to a fresh volume; `docker compose down -v` wipes graph data and resets them.

## Team working rules

- One task per agent conversation. Review the plan before letting the agent code.
- Trunk-based: short-lived `feat/`, `fix/`, `chore/`, `docs/` branches, Conventional Commits, squash-merge via PR with green CI.
- Finish every task with `/verify` (lint, types, import contracts, tests).
- Each member must be able to explain every module they own without the agent. The viva will test this.
