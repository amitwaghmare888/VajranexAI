---
name: evaluation-testing
description: Use when preparing datasets, building synthetic multi-stage cases, writing tests, computing metrics, or running the ablation study for VAJRANEX. Do not use for feature implementation.
---

# Datasets, Testing and Evaluation

Without evaluation this is a demo; with it, it is a research project.

## Data sources (download into data/public/, respect each license)
- Fake job postings: EMSCAD "Real or Fake Job Posting" (Kaggle)
- SMS scam/spam: UCI SMS Spam Collection
- Phishing URLs: PhishTank or OpenPhish feeds; benign URLs from Tranco top list
- Synthetic vs real speech: ASVspoof 2019 LA (or 2021) subset; KAVACH sample clips for demo
- Hindi/Hinglish scam texts: write 30 to 50 by hand from public advisories (cybercrime.gov.in awareness material, RBI/CERT-In advisories), clearly marked synthetic

## Synthetic multi-stage cases (data/cases/)
Real linked multi-stage case data is not public, so build composite cases:
- 120 to 200 cases, each a JSON bundle: evidence items (drawn from the datasets above plus templates), ground-truth stage sequence, ground-truth fraud label, planted shared identifiers across some cases.
- Include 30 percent benign or partial cases (legitimate job offer, genuine bank SMS) so the system can be wrong.
- Split 60/20/20 train/dev/test by case, fixed seed. Tune thresholds only on dev.
- Generator script: `eval/make_cases.py`. Document the method in docs/REPORT_NOTES.md and state clearly in the report that cases are synthetic composites.

## Metrics
- Per agent: precision, recall, F1 on its source dataset (e.g. url_agent on PhishTank vs Tranco sample).
- Case-level fraud detection: precision, recall, F1, ROC-AUC.
- Current stage: accuracy and confusion matrix.
- Next stage: top-1 and top-2 accuracy vs baselines (see fraud-stage-prediction skill).
- Explainability: percentage of claims with at least one artifact (target 100), percentage CONFIRMED claims that are correct on test set.
- Latency per case (p50, p95).

## Ablation (the key experiment)
Run the test set in three modes via a flag:
1. Isolated: each evidence analysed alone, max score wins, no KG
2. KG without cross-case links
3. Full VAJRANEX
Report the difference in case F1, stage accuracy and next-stage top-2. This directly supports (or honestly qualifies) the research gap.

## Decision model comparison
Run the indicator and stage questions through Jev, the LLM (OmniRoute) and local models; report F1, latency, cost per case and calibration (Brier, ECE). See `jev-decision-layer`.

## Testing rules
- pytest, all external APIs mocked with fixtures, `USE_FIXTURES=true` in CI.
- Golden-case tests: 5 hand-built cases with exact expected claims, stage and top-2 prediction.
- Save every eval run to `eval/results/<date>_<mode>.json` and never overwrite.
