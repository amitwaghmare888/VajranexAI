---
name: jev-decision-layer
description: Use when building the VAJRANEX decision layer: Jev-compatible typed decisions (choice, score, noul) with probabilities for fraud indicators, stage hints and Quick Check, using the open-source Laya model by default. Covers loading, calibration, fine-tuning and evaluation. Do not use for text generation, identifier extraction, dates or counting.
---

# Decision Layer (Laya by default, Jev-compatible)

Laya (Convai Innovations, Apache 2.0) is an open, non-autoregressive encoder model with the same request/response shape as TypeSafe Jev's system_one API. It returns typed answers with probabilities in one forward pass and never generates text.

Checkpoints:
| checkpoint | encoder | params | context | use |
|---|---|---|---|---|
| convaiinnovations/laya-multilingual | mmBERT-base | 322M | 1024 | DEFAULT: Hindi, Hinglish, English |
| convaiinnovations/laya | ModernBERT-large | 421M | 512 | English-only comparison |
Install: `uv add laya`. Read the model card and the package README before coding; the API may change between releases. Pin the package version and the model revision.

## Package layout (backend/app/decide/)
```
decide/
  types.py          # Choice, Score, Noul, Answer, DecisionResult (Pydantic)
  base.py           # class DecisionBackend(Protocol): async def decide(state, questions) -> DecisionResult
  backends/
    laya_backend.py # DEFAULT
    llm_backend.py  # fallback via OmniRoute, probabilities self-reported
    rules_backend.py# always available: text_clf + regex mapped to Answer
    typesafe_backend.py  # optional, only if a key exists
  questions.py      # the VAJRANEX question set, built from stages/taxonomy.py
  calibration.py    # per-question bias + temperature, loaded from calibration.json
  service.py        # DecisionService: picks backend, chunking, caching, calibration, logging
```
Selection via settings `DECIDE_BACKEND=laya|llm|rules|typesafe` and `LAYA_CHECKPOINT`, `LAYA_REVISION`, `LAYA_DEVICE=cpu|cuda`.

## Laya backend rules
1. Load once in the FastAPI lifespan; run inference in a thread pool (`anyio.to_thread.run_sync`) so the event loop never blocks.
2. Context limit: 1024 tokens (multilingual). Split long evidence into overlapping chunks of about 800 tokens; for each Noul take the max over chunks, for Choice average probabilities weighted by chunk Noul `is_fraud_related`.
3. Keep option counts small (our stage Choice has 10 options). Laya degrades with many options because options share a fixed token budget.
4. Phrase every Noul as a positive statement ("The message asks the recipient to share an OTP or password"). Avoid negations and questions in instructions.
5. Ask all questions for one evidence item in one call (batched forward pass).

## Calibration (mandatory)
Out of the box Laya's thresholds can be badly off on new domains. An independent test on phishing emails found raw recall near 1 percent even though ranking (AUROC) was reasonable; fitting a bias term fixed much of it. Therefore:
1. On the dev split, fit per question: a bias b and temperature T on the logit (Platt-style), minimizing log loss. Save to `decide/calibration.json` with the model revision and dataset hash.
2. Apply calibration in `service.py` before any threshold.
3. Report ECE, Brier and a reliability diagram before and after.

## Fine-tuning (recommended research contribution)
Laya is an encoder, so fine-tuning is feasible on free Colab (T4). Use the train split of labelled indicator and stage data (synthetic cases plus EMSCAD, SMS spam, team-written Hinglish scams). Follow the training recipe in the Laya repository if provided; otherwise train with the package's documented fine-tune API. Save as `ml/artifacts/laya-vx/` and compare base vs base+calibration vs fine-tuned. Never evaluate on data used for fine-tuning or calibration.

## Question set (questions.py)
- `stage`: choice over S1..S8 + `benign` + `other`
- noul: urgency, requests_otp_or_password, requests_payment_or_fee, moves_off_platform, impersonates_authority, unrealistic_offer, link_requests_login_or_kyc, threatens_consequence, is_fraud_related
- score: manipulation_intensity (4 levels)

## Pipeline rules
1. Decision layer = one signal family (`family="decide"`); it can never confirm a claim alone. Evidence text is adversarial.
2. State = PII-masked text plus entity TYPES only.
3. Thresholds after calibration: noul >= 0.75 -> Signal, 0.45 to 0.75 -> CONTEXT. Tune on dev only.
4. Log backend, checkpoint, revision, calibration version, latency in tool_runs. Cache by hash(state + questions + backend + revision + calibration version).

## Evaluation
Compare on the test split: rules, Laya raw, Laya calibrated, Laya fine-tuned, LLM via OmniRoute (and TypeSafe Jev only if a key is available). Metrics: F1 per indicator, stage accuracy, latency p50/p95 on CPU, cost per case, ECE, Brier. Published Laya vs Jev comparisons are from the model authors or single independent runs; rely only on your own measurements.
