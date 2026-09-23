# VAJRANEX AI: Antigravity Workspace Kit

## What is in here
- `.agents/rules/vajranex-core.md`: always-on project rules
- `.agents/skills/`: 22 project skills (architecture, KAVACH porting, agents, knowledge graph, provenance and claims, stage prediction, report, UI, evaluation, free-tier LLM via OmniRoute, local models, evidence ingestion, premium SaaS UI, Laya decision layer, landing scrollytelling, engineering standards, security hardening, reliability and jobs, chain of custody, campaign intelligence, project documentation, demo and deploy)
- `.github/` CI workflow and PR template, `.pre-commit-config.yaml`, `docs/adr/` with ADR template and ADR 0001 (Laya)
- `.agents/workflows/`: `/verify`, `/new-agent`, `/demo-check`, `/eval-run`
- `ROADMAP.md`: fast-track 5-week sprint plan with exit checks

Start with `START_HERE.md` for the full step-by-step setup.

## Install
1. Copy the `.agents/` folder and `ROADMAP.md` into the root of your VAJRANEX repo.
2. Restart the Antigravity agent session so it detects the skills.
3. Ask the agent: "List the skills and workflows available in this workspace." It should list all 22 skills.
4. If the rules file is not picked up automatically in your Antigravity version, paste its contents into the workspace rules section of Antigravity's customization settings.

## Optional: Google Stitch integration
- Add the Stitch MCP server in Antigravity (MCP Servers, search "Stitch", paste your Stitch API key).
- Google publishes Stitch skills: `npx skills add google-labs-code/stitch-skills --list`, then install `design-md` and `react-components`.

## First prompts to give Antigravity (in order)
1. "Read the vajranex-architecture skill and ROADMAP.md. Scaffold the repository structure for Week 5 only. Do not implement agents yet. Show me the plan before writing code."
2. "Implement core/schemas.py exactly as in the vajranex-architecture skill, plus hashing.py and normalize.py with tests. Then run /verify."
3. "Using the kavach-port skill, read legacy_kavach/backend/src/services/urlLinkAnalyzer.service.js and port it to backend/app/tools/url_intel.py with fixtures and tests."
4. "Use /new-agent to create url_agent."

## Working rules for the team
- One task per agent conversation. Review the plan artifact before letting it code.
- Commit after every passing `/verify`.
- Each member should be able to explain every module they own without the agent. The viva will test this.
