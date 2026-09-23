---
description: Add a new specialist agent end to end
---
1. Read the skills `vajranex-architecture` and `specialized-agent`.
2. Ask which evidence kind the agent handles and which tools it uses, if not stated.
3. Write or port the tool in `backend/app/tools/` (use `kavach-port` if it exists in legacy_kavach).
4. Write the agent in `backend/app/agents/`, register it, add it to the orchestrator fan-out.
5. Add a fixture and tests for tool and agent.
6. Run `/verify`.
