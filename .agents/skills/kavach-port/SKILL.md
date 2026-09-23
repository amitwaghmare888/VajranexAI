---
name: kavach-port
description: Use when reusing or porting logic from the KAVACH reference code (legacy_kavach/) into VAJRANEX tools, such as the URL link analyzer, librosa audio analyzer, scam pattern engine, company check or SIM simulation. Do not use for new features KAVACH never had.
---

# Porting KAVACH Logic into VAJRANEX Tools

KAVACH (github.com/shlokkokk/kavach, author Shlok Shah) is React 19 + Node/Express backend + a Python FastAPI audio-service. VAJRANEX is Python-first, so Node services are re-implemented in Python.

## Use this skill when
- Reading `legacy_kavach/` to understand an existing analyzer
- Re-implementing an analyzer as a VAJRANEX tool

## Mapping
| KAVACH source | VAJRANEX target | Notes |
|---|---|---|
| audio-service/analyzer.py (9 librosa features) | tools/audio_spectral.py | Reuse feature math; return per-feature values and anomaly flags as Signals |
| backend/src/services/urlLinkAnalyzer.service.js | tools/url_intel.py | Port to async httpx. One function per source: safe_browsing, virustotal, urlhaus, abuseipdb, securitytrails, heuristics |
| backend/src/services/ai.service.js | tools/scam_patterns.py + agents/text_agent.py | Rules become a tool; the LLM part becomes the agent |
| backend/src/services/companyVerifier.service.js | tools/company_check.py | Feature-flagged; label as heuristic if no live registry access |
| backend/src/routes/simswap.routes.js (simulation lab) | tools/telecom_sim.py | Emits synthetic telecom_event evidence (location jump, OTP flood, device switch). Label as simulated everywhere |

## Instructions
1. Never edit `legacy_kavach/`. Read it, then write the Python version in `backend/app/tools/`.
2. Put this header on every ported file:
   `# Adapted from KAVACH by Shlok Shah (github.com/shlokkokk/kavach), used with the author's permission. Re-implemented in Python for VAJRANEX AI.`
3. Each external source returns a normalized dict `{source, verdict: malicious|suspicious|clean|unknown, score: 0..1, raw_ref}`. Do not collapse sources into one opaque score; corroboration needs them separately.
4. Every tool must run offline from cached fixtures in `backend/tests/fixtures/` when `USE_FIXTURES=true`, so the demo never depends on API rate limits.
5. Timeouts and rate limits return `unknown`; they never crash the pipeline.
6. One unit test per ported tool using fixtures.

## Do not
- Copy KAVACH UI code (canvas visualizers, landing page). VAJRANEX has its own investigation console.
- Present ported modules as original work in the report. Credit KAVACH for these analyzers.
