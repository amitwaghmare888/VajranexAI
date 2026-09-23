---
name: free-tier-llm
description: Use when writing or changing any LLM call, configuring OmniRoute, handling rate limits, caching, JSON output reliability, or PII masking before prompts in VAJRANEX. Do not use for local ML models.
---

# LLM Access on Free Tier (via OmniRoute)

Note: typed decisions (indicators, stage hints) use the decision layer, by default the open-source Laya model. See skill `jev-decision-layer`.

## Setup
- Run OmniRoute locally: `docker run -d -p 20128:20128 diegosouzapw/omniroute` (or `npm i -g omniroute && omniroute`).
- In its dashboard, add YOUR OWN free keys (e.g. Groq, Google AI Studio Gemini, Cerebras, OpenRouter free models, Mistral). Create two combos:
  - `vx-extract`: fast models with good JSON, fallback chain across at least 3 providers
  - `vx-narrate`: strongest available free model for report narrative
- Do NOT rely on OmniRoute's no-auth/anonymous provider pools for this project. They are unreliable and case evidence contains personal data that must not go to unknown third parties.
- If token compression features break JSON output, disable compression for the `vx-extract` combo.

## Client (backend/app/core/llm.py)
```python
client = AsyncOpenAI(base_url=settings.LLM_BASE_URL, api_key=settings.LLM_API_KEY)  # OmniRoute
async def structured(task: str, text: str, schema: type[BaseModel], combo="vx-extract") -> BaseModel | None:
    key = sha256(f"{combo}|{task}|{text}|{schema.__name__}")
    if hit := cache.get(key): return schema.model_validate_json(hit)
    for attempt in range(2):
        resp = await client.chat.completions.create(model=combo, temperature=0,
                   response_format={"type": "json_object"}, messages=[...schema json in system prompt...], timeout=30)
        try: obj = schema.model_validate_json(strip_fences(resp.choices[0].message.content)); break
        except ValidationError: continue
    else: return None          # caller falls back to rule-based output
    cache.set(key, obj.model_dump_json()); return obj
```
Settings: `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_ENABLED` (false = offline mode).

## Rules
1. Every LLM call has a non-LLM fallback. If `structured` returns None, the agent uses rule/ML output and marks `llm_used=false` in the tool_run.
2. Minimize calls: one extraction call per evidence item, one narrative call per report. No LLM in corroboration, stage or prediction.
3. PII masking: before any prompt, `tools/pii_mask.py` replaces phones, emails, account/UPI IDs, Aadhaar-like and card-like numbers with placeholders (`<PHONE_1>`). Identifiers are extracted locally by regex/phonenumbers, never by the LLM. Map placeholders back after the response.
4. Truncate inputs to 6,000 characters; for longer docs send the first and last parts plus lines with detected signals.
5. Log provider, model, latency and tokens per call into tool_runs for the Settings/Health page.
6. Concurrency cap of 3 simultaneous LLM calls (asyncio.Semaphore) to stay under free-tier rate limits.
