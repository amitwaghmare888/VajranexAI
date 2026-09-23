---
name: fraud-stage-prediction
description: Use when implementing the fraud stage taxonomy, current-stage classification, next-stage prediction, transition matrix, or MITRE ATT&CK mapping in VAJRANEX. Do not use for per-evidence agent logic.
---

# Fraud Stage Classification and Next-Stage Prediction

This is the part faculty will question hardest. Keep it explainable and measurable.

## Taxonomy (stages/taxonomy.py)
| Id | Stage | Typical evidence | ATT&CK reference (verify on attack.mitre.org) |
|---|---|---|---|
| S1_INITIAL_CONTACT | Initial contact | unsolicited job offer, cold message | T1598 Phishing for Information |
| S2_SOCIAL_ENGINEERING | Trust building, urgency | urgency words, off-platform move, fee request | T1656 Impersonation |
| S3_PHISHING_DELIVERY | Malicious link or file | malicious URL, lookalike domain | T1566 Phishing |
| S4_CREDENTIAL_HARVEST | Data or OTP collection | KYC form, OTP request, login page | T1598 / T1111 MFA Interception |
| S5_IMPERSONATION | Deepfake or voice manipulation | synthetic voice features, authority claim | T1656 Impersonation |
| S6_ACCOUNT_TAKEOVER | SIM swap, account compromise | SIM events, device switch, OTP flood | Mobile T1451 SIM Card Swap, T1078 Valid Accounts |
| S7_FINANCIAL_EXPLOITATION | Payment extraction | payment request, UPI/account IDs | T1657 Financial Theft |
| S8_MONEY_MOVEMENT | Layering, mule accounts | transfers to multiple accounts | T1657 Financial Theft |

These are the project's own lifecycle stages. ATT&CK IDs are reference mappings for standard vocabulary, not a claim that ATT&CK defines these fraud stages.

## Current-stage classification (stages/classifier.py)
1. Collect StageHints from all findings and from CONFIRMED/INFERRED claims.
2. Stage score = sum of hint confidences weighted by claim status (CONFIRMED 1.0, INFERRED 0.6, CONTEXT 0.2).
3. "Reached" stages = score >= threshold (tune on dev set, start at 0.5). Current stage = highest reached stage in lifecycle order.
4. Output: `{current_stage, reached_stages[], per_stage_scores{}, evidence_per_stage{}}`.

## Next-stage prediction (stages/transitions.py)
Model: first-order transition prior combined with graph evidence, all explainable.
1. Prior matrix P0[s][s'] written by the team from fraud typologies (document the source for each nonzero cell in docs/REPORT_NOTES.md).
2. Learned matrix P1 from stage sequences in the labeled synthetic training cases, Laplace smoothing alpha=1.
3. P = normalize(lambda*P0 + (1-lambda)*P1), lambda tuned on dev set (start 0.5).
4. Evidence adjustment: multiply P[current][s'] by boost factors from `graph_features`, e.g. victim phone has SIM_EVENT -> boost S6 by 1.5; Account nodes present with payment request -> boost S7 by 1.5. Keep boosts in a config table with a reason string.
5. Renormalize. Return top-2 `{stage, probability, because: [feature reasons], supporting_claim_ids}`.
6. Always phrase as an assessment: "Likely next stage", never "will happen".

## Baselines to report (eval/)
- Majority next stage
- Prior-only (P0)
- Learned-only (P1)
- Full model (P0 + P1 + graph boosts)
Metrics: top-1 and top-2 accuracy on held-out cases, confusion matrix for current stage.

## Instructions
1. Everything here is deterministic Python. No LLM in classification or prediction; the LLM only verbalizes the result in the report.
2. Store matrices and boosts in `stages/config.yaml`.
3. Unit test: a case with SIM events and credential-harvest evidence must predict S6 in top-2.
