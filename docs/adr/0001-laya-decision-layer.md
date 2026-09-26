# ADR 0001: Laya as the default decision model

Status: accepted
Date: 2026-09-23

## Context
The pipeline needs fast typed decisions (fraud indicators, stage hints) with probabilities. TypeSafe Jev fits the interface but is paid and closed. The project must run on free tiers and offline.

## Decision
Use the open-source Laya model (Apache 2.0, laya-multilingual checkpoint) behind a Jev-compatible DecisionBackend interface, with per-question calibration on the dev split. LLM and rules backends remain as fallbacks; Jev is optional for comparison only.

## Alternatives considered
TypeSafe Jev (paid, closed, data leaves the machine). Logit readout from a small decoder LLM (slower on CPU, weaker calibration). LLM structured output via OmniRoute (uses quota, self-reported probabilities).

## Consequences
Runs offline and free; evidence stays local. Requires calibration and ideally fine-tuning on our data, and evaluation to justify thresholds. Laya is new, so the package and model revision are pinned.

## Pinned versions (2026-09-26, P4)
- Package: `laya==0.3.20` (PyPI, Apache 2.0), in the optional uv dependency group `ml` so default installs and CI stay light. Resolved with `torch 2.14.0`, `transformers 5.17.0` and `huggingface-hub 1.33.0` (see `backend/uv.lock`).
- Checkpoint: `convaiinnovations/laya-multilingual` (mmBERT-base encoder, `max_len` 1024, `head_max_len` 256), revision `e4e9ddf21a7b1903b7acffd8814ad4307bf63a67`, set as `LAYA_REVISION`.
- `laya.Agent` has no revision argument. The backend downloads the pinned revision with `huggingface_hub.snapshot_download(revision=...)` and passes the local snapshot directory to `laya.Agent`.
- `DECIDE_BACKEND` defaults to `rules`. Laya is enabled per machine. Until calibration is fitted on the dev split, `decide/calibration.json` is absent and the identity transform applies.
