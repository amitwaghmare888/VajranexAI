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
