---
description: Run all checks before marking a task done
---
1. `cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy app && uv run lint-imports`
// turbo
2. `cd backend && USE_FIXTURES=true uv run pytest -q`
3. `cd frontend && pnpm lint && pnpm typecheck && pnpm test -- --run`
4. If any step fails, fix it and rerun from step 1.
5. Report: files changed, tests added, anything still stubbed.
