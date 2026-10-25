# VAJRANEX AI task runner. Run `just` to list recipes.
# Recipes run in PowerShell on Windows and sh elsewhere; they avoid `cd` so both shells work.

set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]
set dotenv-load := true

api_host := env("API_HOST", "127.0.0.1")
api_port := env("API_PORT", "8000")

# List available recipes
default:
    @just --list --unsorted

# Install all dependencies (backend venv, frontend, root dev tooling)
install:
    uv --directory backend sync
    pnpm --dir frontend install
    pnpm install

# Migrate the dev database (never resets it), then run backend and frontend together (Ctrl+C stops both)
dev: migrate
    pnpm exec concurrently --kill-others --names "api,web" --prefix-colors "cyan,magenta" "just backend" "just frontend"

# Run the FastAPI backend with auto-reload
backend:
    uv --directory backend run uvicorn app.main:create_app --factory --reload --host {{ api_host }} --port {{ api_port }}

# Run the Vite dev server (http://localhost:5173)
frontend:
    pnpm --dir frontend dev

# Run all tests
test:
    uv --directory backend run pytest -q --cov=app
    pnpm --dir frontend test

# End-to-end test against running servers (see frontend/playwright.config.ts for E2E_* variables)
e2e:
    pnpm --dir frontend e2e

# Lint, type-check and verify import boundaries (no changes made)
lint:
    uv --directory backend run ruff check .
    uv --directory backend run ruff format --check .
    uv --directory backend run mypy app eval
    uv --directory backend run lint-imports
    pnpm --dir frontend lint
    pnpm --dir frontend typecheck
    pnpm --dir frontend format:check

# Auto-format and apply safe lint fixes
fmt:
    uv --directory backend run ruff format .
    uv --directory backend run ruff check --fix .
    pnpm --dir frontend format

# Apply database migrations (SQLite by default, see DATABASE_URL)
migrate:
    uv --directory backend run alembic upgrade head

# Start Neo4j in Docker (browser http://localhost:7474)
neo4j:
    docker compose up -d neo4j

# Regenerate frontend API types from the backend OpenAPI schema
gen-api:
    uv --directory backend run python -m scripts.export_openapi
    pnpm --dir frontend gen:api

# Create the demo workspace, admin and investigator from .env (idempotent). Demo cases: Sprint 1.
seed: migrate
    uv --directory backend run python -m scripts.seed

# Fresh offline demo: rebuild the separate demo database (never the dev one), investigate the demo cases, start the app (Ctrl+C stops)
demo:
    uv --directory backend run python -m scripts.demo

# Rebuild the demo database and its investigated cases without starting the app
demo-reset:
    uv --directory backend run python -m scripts.demo --no-serve

# Check the running demo: cases and risks, campaign, watchlist, Quick Check, evaluation, printable report
demo-check:
    uv --directory backend run python -m scripts.demo_check

# Record the backup demo videos into docs/demo/ (needs `just demo` running and ffmpeg on PATH)
demo-video:
    pnpm --dir frontend exec node scripts/demo-video.mjs

# Download the UCI SMS Spam Collection for the evaluation (network, once; gitignored)
eval-data:
    uv --directory backend run python -m eval.uci

# Run the evaluation and ablation offline on the test split (docs/EVALUATION.md); writes backend/eval/results
eval:
    uv --directory backend run --group eval python -m eval.run
