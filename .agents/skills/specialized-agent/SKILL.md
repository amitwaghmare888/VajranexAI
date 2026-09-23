---
name: specialized-agent
description: Use when creating or modifying a VAJRANEX specialist agent (text/chat, document, URL, voice, telecom) that analyses one evidence type and returns an AgentFinding. Do not use for corroboration, stage or prediction logic.
---

# Building a Specialist Agent

## Use this skill when
- Adding a new evidence type or improving an agent in `backend/app/agents/`

## Agent template
```python
class UrlAgent(BaseAgent):
    name = "url_agent"
    handles = {"url"}   # also receives URLs extracted by text/document agents

    async def run(self, ev: EvidenceItem, ctx: RunContext) -> AgentFinding:
        run = ctx.prov.start_tool_run(tool="url_intel", evidence_id=ev.id,
                                      evidence_sha256=ev.sha256, params={"url": ev.text})
        results = await url_intel.analyze(ev.text)
        artifacts = [ctx.prov.add_artifact(run.id, kind="ti_verdict", payload=r) for r in results]
        ctx.prov.finish_tool_run(run.id, status="ok")
        signals = [to_signal(r, a.id) for r, a in zip(results, artifacts) if r["verdict"] != "clean"]
        entities, relations = extract_url_entities(ev.text)   # URL -> Domain -> IP
        hints = stage_hints_from_signals(signals)              # malicious URL -> S3_PHISHING_DELIVERY
        return AgentFinding(agent=self.name, evidence_id=ev.id, tool_run_ids=[run.id],
                            entities=entities, relations=relations, signals=signals,
                            stage_hints=hints, summary=summarize(signals))
```

## Agents
- text_agent (text, chat): scam pattern rules (urgency, advance fee, move to WhatsApp/Telegram, OTP or KYC request, authority impersonation, too-good salary), LLM entity extraction (phones, emails, URLs, orgs, amounts, UPI/account IDs). Handle English, Hindi and Hinglish.
- document_agent (pdf): pdfplumber text and metadata (creator, producer, dates), embedded links; reuse text_agent logic on extracted text. Metadata anomalies become signals.
- url_agent (url): url_intel tool, canonical URL, typosquat heuristic against a brand list.
- voice_agent (audio): audio_spectral tool (9 features), optional transcript via faster-whisper passed to text_agent. Audio is optional evidence, never required.
- telecom_agent (telecom_event): SIM swap indicators from simulated events and IPQualityScore lookups.

## LLM extraction rules
1. Use `core/llm.py` `structured(prompt, schema)`: Pydantic validation, one retry on invalid JSON, Groq first then Gemini fallback.
2. Temperature 0 for extraction. Give the model only this evidence item.
3. Validate every entity with `core/normalize.py` (E.164 phones via phonenumbers, lowercase emails, canonical URLs, registered domain via tldextract). Drop anything that fails.
4. An LLM-proposed signal must include a verbatim span from the evidence; store the span in the artifact. No span, no signal.

## Instructions
1. One agent per file, registered in `agents/__init__.py` REGISTRY.
2. Agents never write to Neo4j; they return findings and `kg/writer.py` writes.
3. Each agent gets a fixture-based test asserting entities and signals.
