# VAJRANEX AI

Major project: "VAJRANEX AI: A Multi-Agent Knowledge Graph Framework for Early Detection and Prediction of Multi-Stage Cyber Fraud".

## Always-on rules
@.agents/rules/vajranex-core.md

## Before any task
- Read START_HERE.md and ROADMAP.md to know the current sprint.
- Read the `engineering-standards` skill before writing any code, plus the feature skill that matches the task (skills are in .claude/skills).
- For anything bigger than one file, present a plan and wait for approval before editing.

## Environment
- Windows 11, PowerShell. Python 3.11 with uv, Node 20 with pnpm, Docker Desktop.
- Task runner is `just` (justfile), not make.

## Hard boundaries
- Never edit legacy_kavach/ (read-only reference, used with the author's permission) or .agents/.
- Secrets only in .env. Never commit .env.
- One task per session. Finish with /verify, then stop and summarize changed files.

## Source of truth
.agents/ holds the canonical skills and workflows; .claude/skills and .claude/commands are copies for Claude Code.
