# VAJRANEX AI: Evaluation

Sprint 5. This document fixes the evaluation design before any number is computed; results, error
analysis and conclusions are added below the design once `just eval` has run. Nothing in sections
1 to 6 was changed after looking at test-split results.

## 1. Questions

1. Does the system separate scam messages from genuine ones (binary detection), in English,
   Hinglish and Hindi, and per scam type?
2. Does it name the fraud stages a message shows (reached stages, current stage)?
3. Does it predict the next stage of a multi-message conversation better than simple baselines?
4. Are the claims it marks CONFIRMED correct?
5. What does each layer add (ablation A to D), and how does the system compare with a keyword
   spam filter and a Naive Bayes classifier?
6. Does campaign detection group linked cases, with and without label propagation?
7. How long does one offline investigation take?

## 2. Datasets

All hand-written data is synthetic. Every phone number, UPI ID, account, email, domain and name is
invented; links use invented domains or reserved test pages. Files live in `backend/eval/data/`
(see its README); licences are in `docs/ATTRIBUTION.md`.

| Set | File | Size target | Used for |
|---|---|---|---|
| Hand-labelled Indian messages | `messages.json` | at least 60 scam and 30 genuine, English, Hinglish and Hindi (Devanagari) | detection, risk, stages, claims, ablation |
| Stage sequences | `sequences.json` | at least 15 multi-message chats, a stage per message | current stage and next stage |
| UCI SMS Spam Collection | downloaded by `just eval-data` into `data/public/uci_sms_spam/` (gitignored, never committed) | 5,574 English SMS | binary detection only; Naive Bayes training (dev part) |
| Campaign fixtures | `backend/tests/golden/campaigns/fixtures.py` (existing) | 30 cases | campaign pairwise precision and recall |
| Threat-intelligence listing | `ti_listing.json` | one entry per link in the messages | fixtures for modes C and D |

### 2.1 Hand-labelled messages
Scam types: job/task, KYC/bank phishing, digital arrest, customs/parcel, lottery,
crypto/investment, loan app, electricity bill, refund/screen share. Genuine types: bank alerts,
OTP messages, interview invites, delivery updates, family chats, work chats. The existing golden
and trial texts are reused (marked with their `source`).

Each item: `id`, `text`, `language` (`en`, `hinglish`, `hi`), `label` (`scam`, `genuine`),
`scam_type` (scams) or `genuine_type` (genuine), `reached` (expected reached stages),
`current` (expected current stage), `true_claims` (claim templates that are factually correct for
the message), `source`.

Stage labelling guide (one message can show several stages; `current` is the latest reached stage
in lifecycle order, which is how the system defines it):

| Stage | Label it when the message ... |
|---|---|
| S1 Initial contact | makes an unsolicited approach: an offer, a selection, a win, a "problem" with the victim's account or parcel |
| S2 Social engineering | applies pressure or builds false trust: urgency, secrecy, unrealistic returns, moving to WhatsApp or Telegram |
| S3 Phishing delivery | delivers a link, app or QR code meant to deceive or harvest (a WhatsApp or Telegram group link is S2, moving off-platform) |
| S4 Credential harvest | asks for an OTP, PIN, password, card, KYC or Aadhaar/PAN details |
| S5 Impersonation | claims to speak for a real bank, government agency, police, courier, utility or well-known company (a company the scammer invented is not impersonation) |
| S6 Account takeover | tries to gain control of an account, device or number (remote-access app, SIM swap, linked device) |
| S7 Financial exploitation | asks the victim to pay (fee, fine, deposit, tax, charge) |
| S8 Money movement | moves the money on: "safe account" transfers, mule accounts, splitting or forwarding funds |

Genuine items have no reached stage and no current stage.

`true_claims` uses the corroboration template ids: `coordinated_scam_indicators` (the message is a
scam), `payment_request`, `credential_request`, `malicious_link` (a link in a scam message),
`brand_lookalike` (a domain imitating a brand the message names), `organization_named` (the
message names an organisation; context). A claim of any other template, or one about a genuine
message other than `organization_named`, counts as incorrect.

### 2.2 Stage sequences
Each sequence is a chat (`sender`, `text`, `stages` per message: the stages that message shows;
victim replies have none). It is investigated prefix by prefix as one pasted chat. For a prefix
ending at message k:
- truth reached = the stages of messages 1..k; truth current = the latest of them in lifecycle order;
- truth next = the stages of the first later message that shows a stage not yet reached (only those
  new stages); prefixes with no such message are not scored for next stage. Top-1 is correct when
  the first prediction is in that set, top-2 when either of the two is;
- a prefix is scored only when message k shows a stage (the scammer just acted).

### 2.3 UCI SMS Spam Collection
Almeida, Hidalgo and Yamakami (2011), UCI Machine Learning Repository, CC BY 4.0. Used for binary
detection only. Limitations stated with every number: English only, mostly 2000s UK SMS, and
spam is not fraud (a promotional message is spam but no fraud stage applies). The VAJRANEX pipeline
and both baselines run on the whole UCI test part. (The first draft of this design used a sample,
because each run writes a full provenance record; a probe before any evaluation run measured
about 0.1 s per offline investigation, so the sample was dropped. No result was looked at.)

### 2.4 Threat-intelligence fixtures
Modes C and D need threat-intelligence answers without network or keys. `ti_listing.json` lists
which links the feeds "know". To avoid assuming perfect feeds, a fixed seeded half of the scam links
is listed as malicious (VirusTotal detections plus Safe Browsing for some), the rest has no record,
and links in genuine messages are recorded as clean. The listing is generated once by
`python -m eval.make_ti_listing` and committed. This is an assumption about feed coverage, not a
measurement of it (see threats to validity).

## 3. Splits

- Seed `20261024` for every random choice (split, UCI sample, threat-intelligence listing).
- Hand-labelled messages: dev 40 percent, test 60 percent, stratified by label and language
  (`split.json`, generated once by `python -m eval.make_split` and committed).
- UCI: dev 40 percent, test 60 percent, stratified by label. Naive Bayes is trained on UCI dev only.
- Sequences and campaign fixtures are test-only (nothing is tuned on them).
- Thresholds and stage weights may be examined on dev only. Every change is recorded in section 7
  with its dev evidence. The test split is run only after the configuration is frozen.

## 4. Metrics

Pure functions in `backend/eval/metrics.py`, each with unit tests.

| Area | Metric |
|---|---|
| Detection | scam = risk MEDIUM or above. Precision, recall, F1, accuracy, confusion matrix; per language and per scam type; false-positive examples listed |
| Risk | distribution of risk levels per label |
| Stages | current-stage accuracy (all items and scam items); per-stage precision and recall of "reached"; macro F1 over stages |
| Next stage | top-1 and top-2 accuracy on sequence prefixes |
| Claims | share of CONFIRMED claims that are correct (against `true_claims`); the same for INFERRED, for context |
| Campaigns | pairwise precision and recall against the planted campaigns |
| Latency | median and p95 seconds per investigation (offline, fixtures, rules backend, no LLM) |

Rates with a zero denominator are reported as "n/a", never as 0 or 1.

## 5. Ablation and baselines

Every item is investigated by the real pipeline (offline: rules decision backend, no LLM,
threat-intelligence fixtures). An evaluation-only capture node records each run's findings, hints
and claims, so modes A to C are computed from the same run as D:

| Mode | Signals used | Decision rule |
|---|---|---|
| A. Pattern rules only | `pattern:` signals and their stage hints | isolated: risk = highest severity of a used signal with confidence 0.5 or more; stages from the used hints alone; next stage from the prior with no graph boosts |
| B. A + decision layer (rules backend) | A plus `decide:` signals and the decision stage hint | as A |
| C. B + threat intelligence (fixtures) | B plus the URL agent (local link heuristics and threat-intelligence verdicts) and its S3 hint | as A |
| D. Full system | everything | the system's own report: corroborated claims across families, knowledge graph, cross-case evidence (the test items share one workspace, investigated in id order) |
| D without cross-case | everything | as D, each item in its own workspace |

Baselines (detection only):
- **Keyword filter**: flags a message containing any word of a fixed list of 25 common English spam
  and scam words, written before any data was examined (`eval/baselines.py`).
- **Naive Bayes**: scikit-learn `CountVectorizer` + `MultinomialNB` (default settings), trained on the
  UCI dev part. Evaluated on the UCI test part and, as a transfer test, on the hand-labelled test
  split.

Next-stage baselines: **lifecycle successor** (the next unreached stage in S1..S8 order) and
**prior only** (the transition prior row of the true current stage, no evidence).

Campaigns: the golden fixtures with the configured detection, and with label propagation off (no
component is split).

scikit-learn and matplotlib are an evaluation-only dependency group (`uv sync --group eval`); the
app never imports them or `eval/` (import-linter contract).

## 6. Reproducibility

- `just eval-data` downloads the UCI collection (network, once). `just eval` runs everything
  offline: `uv --directory backend run --group eval python -m eval.run`.
- Outputs in `backend/eval/results/`: `summary.json` (every metric), CSV tables, `charts/*.png`.
  Every file except `latency.json` is byte-identical between runs on the same code and data
  (latency depends on the machine).
- `summary.json` records the seed, split sizes, and the SHA-256 of every data file.
- Without the UCI download or the `eval` group, the affected sections are marked "not run" with
  the reason; the rest still runs.

## 7. Changes made on the dev split

Everything in this section was decided on the dev split (41 messages) before the test split was
run once. The test split was not looked at while choosing.

### 7.1 QA-29: a look-alike link reaches S3 without threat intelligence (adopted)
Cause: the brand look-alike heuristic gives an S3 hint of 0.75; hints are weighted 0.6, so it
scored 0.45 and missed the 0.5 "reached" threshold whenever no feed answered. Candidates were
re-scored from the captured hints and claims of two dev runs (`backend/eval/tune.py`, output
`backend/eval/results/dev/stage_tuning.json`):

| Candidate | Dev, TI fixtures: macro F1 / S3 P / S3 R | Dev, TI unreachable: macro F1 / S3 P / S3 R |
|---|---|---|
| Before (hint weight 0.6, threshold 0.5) | 0.335 / 1.00 / 0.75 | 0.278 / 1.00 / 0.25 |
| Global hint weight 0.67 | 0.361 / 1.00 / 1.00 | 0.361 / 1.00 / 1.00 |
| Threshold 0.45 | 0.364 / 1.00 / 0.75 | 0.307 / 1.00 / 0.25 |
| **S3 hint weight 0.7 (adopted)** | **0.353 / 1.00 / 1.00** | **0.353 / 1.00 / 1.00** |
| S3 hint weight 0.8 | 0.353 / 1.00 / 1.00 | 0.353 / 1.00 / 1.00 |
| Look-alike claim also counts for S3 | 0.353 / 1.00 / 1.00 | 0.335 / 1.00 / 0.75 |

The threshold change does not fix QA-29 (0.6 x 0.75 lands just under 0.45 in floating point). The
global hint weight and the S3-only weight both fix it in both conditions; they differ only in S1
(one more dev item reaching S1 with the global change), which is outside QA-29 and within the noise
of 41 items, so the narrowest change was adopted: `stage_hint_weights: {S3_PHISHING_DELIVERY: 0.7}`.
Tests: `tests/golden/test_lookalike_reaches_s3.py` (the SBI KYC SMS with threat intelligence
unreachable and switched off reaches S3, S4 and S5), a classifier unit test, and the offline variant
of the `phishing_link_case` golden (it had pinned the bug: S3 not reached). All other goldens and
the benign trial pack pass unchanged. Not adopted, recorded for later: the 0.45 threshold raised
dev current-stage accuracy from 0.38 to 0.46; that is stage calibration beyond this run's scope.

### 7.2 EVAL-1: decision-layer indicators never reach a claim (found, deferred)
On dev, the full system (D) detected fewer scams than mode C (recall 0.77 against 0.88). Tracing
the misses (`s-cry-06`, `s-job-04`, `s-lot-04`) showed the cause: the rules decision backend answers
nine indicator questions, and answers of 0.75 or more become MEDIUM-or-higher signals, but the
"coordinated scam indicators" template reads only `decide:is_fraud_related`. Strong answers such
as `threatens_consequence` (0.76) or `moves_off_platform` (0.81) are computed and recorded, then
dropped by corroboration, so they cannot affect risk. (Pattern and LLM indicators all feed the
template; the architecture document lists "decision layer" as one of its families.)

The direct fix (the template reads every `decide:` signal) raised dev D to precision 0.92, recall
0.88, F1 0.90 (from 0.91, 0.77, 0.83) but made a genuine bank alert in the benign trial pack gain a
coordinated-indicators claim, and the spec requires that pack to pass. A narrower rule (for example
only answers at signal strength) is a design decision for the team, so the code was left as it is
and every number below is for the code as it is. Recommended for Sprint 6.
(Resolved after v1: see section 7.4 and section 14.)

### 7.3 Evaluation code fixes found on dev
- F1 for a class that has truth but is never predicted is 0, not n/a (otherwise S6 and S8, which
  the system never names, dropped out of the stage macro average and flattered it). Unit-tested.
- Result files are written with LF line endings on every platform (byte-identical reruns).
- One process note: the first smoke run of `eval.run --tiny` (a mechanics check before the
  configuration was frozen) used the first 4 test messages. Only aggregate numbers on those 4 were
  printed, nothing was tuned from them, and the smoke sample was then switched to dev messages.

### 7.4 EVAL-1 resolved: strong decision-layer indicators feed the coordinated claim (adopted)
Chosen on the dev split only, after the v1 test results in sections 8 to 13 had been seen (see
section 14). Candidates were compared by `backend/eval/tune_decision.py` (output
`backend/eval/results/dev/decision_tuning.json`): it investigates the 41 dev messages and the
four benign trial-pack messages once, then rebuilds the coordinated-indicators claim under each
rule from the captured signals and recomputes risk. The rule now in the pipeline reproduces the
pipeline's own risk on every dev item, and the "before" row reproduces v1.

"Genuine with a coordinated claim" counts dev genuine messages with an INFERRED or CONFIRMED
coordinated-indicators claim; "pack" is the benign trial pack (all four LOW with no such claim).

| Candidate (dev, full system) | Precision | Recall | F1 | False positives | Misses recovered | Genuine with a coordinated claim | Pack |
|---|---|---|---|---|---|---|---|
| Before (v1: `is_fraud_related` only) | 0.91 | 0.77 | 0.83 | 2 | | 2 | pass |
| Direct fix (every recorded decision answer) | 0.92 | 0.88 | 0.90 | 2 | 3 | 7 | **fail** |
| 1. Answers at signal strength (0.75 or more) | 0.92 | 0.88 | 0.90 | 2 | 3 | 2 | pass |
| 2. As 1, a decision-only claim capped at Medium | 0.92 | 0.88 | 0.90 | 2 | 3 | 2 | pass |
| 3. As 1, not in a text with safety advice | 0.92 | 0.88 | 0.90 | 2 | 3 | 2 | pass |
| 4. As 1, only indicators with no template of their own | 0.92 | 0.88 | 0.90 | 2 | 3 | 2 | pass |
| **5. As 4, without impersonation and urgency (adopted)** | **0.92** | **0.88** | **0.90** | **2** | **3** | **2** | **pass** |
| 5 at 0.80 instead of 0.75 | 0.91 | 0.81 | 0.86 | 2 | 1 | 2 | pass |

The misses recovered are `s-cry-06` (`threatens_consequence` 0.76), `s-job-04`
(`moves_off_platform` 0.81) and `s-lot-04` (`unrealistic_offer` 0.76), each LOW to MEDIUM. The two
false positives are the same in every row (`g-bank-04`, `g-del-04`): they come from the pattern
rules and the payment and credential templates, which EVAL-1 does not touch, so no candidate adds
a false positive. The direct fix fails the pack because the genuine bank alerts score
`impersonates_authority` 0.56: a recorded but weak answer becomes a LOW claim.

Candidates 1 to 5 tie on dev, so the narrowest was adopted: candidate 5 admits the fewest
answers. The request indicators (payment, OTP, login link) already feed their own templates, so
adding them changes no risk (candidate 4 against 1); impersonation and urgency are what genuine
bank and courier alerts show (the Hindi SBI alert `g-bank-04` scores urgency 0.81 for "contact
your bank immediately"). Candidates 2 and 3 changed nothing on dev. Candidate 5 also has
candidate 2's property by construction: the three indicators it admits are Medium severity, so
the decision layer alone raises risk to Medium at most through this template. The rules backend
is the lexical family, as are the pattern rules, so the claim stays INFERRED; the decision layer
still cannot confirm a claim alone. The 0.80 row shows the threshold matters: two of the three
recoveries sit at 0.76.

Change: `coordinated_scam_indicators` gains `strong_prefixes` for `decide:threatens_consequence`,
`decide:moves_off_platform` and `decide:unrealistic_offer`, counted at `SIGNAL_STRENGTH` (0.75,
the decision layer's signal band) or more (`app/corroboration/templates.py`; corroboration
engine version 3). Tests: `tests/golden/test_decision_indicators.py` (the three dev misses are
MEDIUM with an INFERRED claim, and failed before the fix; the two genuine bank alerts stay LOW with
no coordinated claim) and three corroboration unit tests. Every golden test, the benign trial pack
and the corroboration unit tests pass. The dev run under the frozen configuration
(`backend/eval/results/dev/`) gives D precision 0.92, recall 0.88, F1 0.90, equal to mode C; stage
metrics are unchanged (the template names no stage). Limitation: three indicators were chosen
because they are the ones genuine senders rarely show, and they are also exactly the ones the dev
misses needed; 26 dev scams cannot separate those reasons.

---

# Results (test split, frozen configuration)

> Sections 8 to 13 are evaluation v1 (before the EVAL-1 fix); its files are now in
> `backend/eval/results/v1/`. Evaluation v2, after EVAL-1, is in section 14.

Produced by `just eval` with the configuration frozen in section 7. Files: `backend/eval/results/`
(`summary.json`, `headline.csv`, `items.csv`, `claims.csv`, `sequences.csv`, `latency.json`,
`charts/`). A second run reproduced `items.csv`, `claims.csv`, `sequences.csv` and every metric
section of `summary.json` byte for byte; only `latency.json` depends on the machine.

## 8. Data used

| Set | Size |
|---|---|
| Hand-labelled test split | 61 messages: 40 scam, 21 genuine (English 31, Hindi 14, Hinglish 16) |
| Hand-labelled dev split (tuning only) | 41 messages: 26 scam, 15 genuine |
| Stage sequences | 16 chats, 70 scored prefixes, 50 with a next stage |
| UCI SMS Spam | dev 2,230 (299 spam), test 3,344 (448 spam) |
| Campaign fixtures | 30 cases, 54 true same-campaign pairs |

## 9. Ablation and baselines

A message counts as scam when its risk is Medium or above. "Stages macro F1" is over the eight
stages; "next top-1/2" is on the 50 sequence prefixes with a next stage; "confirmed correct" is the
share of CONFIRMED claims that are correct; UCI F1 is spam detection on the UCI test part.

| Mode or baseline | Precision | Recall | F1 | Accuracy | Current stage (scams) | Stages macro F1 | Next top-1 | Next top-2 | Confirmed correct | UCI F1 |
|---|---|---|---|---|---|---|---|---|---|---|
| A. Pattern rules only | 0.96 | 0.63 | 0.76 | 0.74 | 0.05 | 0.08 | 0.02 | 0.04 | n/a | 0.19 |
| B. A + decision layer (rules) | 0.94 | 0.83 | 0.88 | 0.85 | 0.18 | 0.17 | 0.12 | 0.14 | n/a | 0.25 |
| C. B + threat intelligence | 0.95 | **0.95** | **0.95** | **0.93** | 0.18 | 0.28 | **0.20** | **0.28** | n/a | 0.25 |
| D without cross-case | 0.94 | 0.85 | 0.89 | 0.87 | **0.30** | **0.32** | 0.12 | 0.26 | 1.00 | 0.19 |
| D. Full system | 0.94 | 0.85 | 0.89 | 0.87 | **0.30** | **0.32** | 0.12 | 0.26 | **1.00** (10 of 10) | 0.19 |
| Keyword filter | 0.75 | 0.30 | 0.43 | 0.48 | | | | | | 0.72 |
| Naive Bayes (trained on UCI dev) | 0.73 | 0.55 | 0.63 | 0.57 | | | | | | **0.94** |

![Detection ablation](../backend/eval/results/v1/charts/detection_ablation.png)

Per language (precision / recall / F1):

| Mode | English (31) | Hindi (14) | Hinglish (16) |
|---|---|---|---|
| A | 1.00 / 0.63 / 0.77 | 1.00 / 0.60 / 0.75 | 0.88 / 0.64 / 0.74 |
| B | 0.94 / 0.84 / 0.89 | 1.00 / 0.70 / 0.82 | 0.91 / 0.91 / 0.91 |
| C | 0.95 / 0.95 / 0.95 | 1.00 / 1.00 / 1.00 | 0.91 / 0.91 / 0.91 |
| D | 0.94 / 0.89 / 0.92 | 1.00 / 0.80 / 0.89 | 0.90 / 0.82 / 0.86 |

Full-system recall per scam type: customs/parcel, digital arrest, job/task, loan app and
refund/screen share 1.00; electricity bill 0.75; KYC phishing and crypto/investment 0.67; lottery
0.50. False positives by genuine type: one bank alert and one family chat; none among OTP
messages, interview invites, delivery updates or work chats. The false positives are listed in
`summary.json` (`messages.D.detection.false_positives`) and analysed in section 11.

Risk per true label (full system):

| Label | Low | Medium | High | Critical |
|---|---|---|---|---|
| Scam (40) | 6 | 8 | 18 | 8 |
| Genuine (21) | 19 | 1 | 1 | 0 |

![Risk distribution](../backend/eval/results/v1/charts/risk_distribution.png)

## 10. Stages, next stage, claims, campaigns, latency

**Reached stages (full system).** Every stage the system names is correct (precision 1.00 for each
stage it predicts), but recall is low: S1 0.03, S2 0.22, S3 0.77, S4 0.09, S5 0.26, S6 0.00, S7
0.50, S8 0.00 (support 37, 37, 13, 11, 27, 4, 18, 1). Current-stage accuracy is 0.54 over all
items (genuine items rightly have none) and 0.30 over scams. The system is conservative: when it
names a stage it is right, but it names too few (section 11, causes 9 and 10).

![Stages reached](../backend/eval/results/v1/charts/stages_reached.png)

**Next stage (16 sequences, 50 scored prefixes).**

| Predictor | Top-1 | Top-2 |
|---|---|---|
| Full system, end to end (its own current stage) | 0.12 | 0.26 |
| Mode C, end to end | 0.20 | 0.28 |
| System predictor given the true current stage | 0.30 | 0.64 |
| Baseline: prior only, true current stage | 0.30 | 0.64 |
| Baseline: lifecycle successor, true current stage | 0.34 | 0.44 |

Current-stage accuracy on the prefixes: A 0.14, B 0.26, C 0.29, D 0.34. Given the right current
stage, the transition prior beats the lifecycle-successor baseline at top-2 (0.64 against 0.44)
but not at top-1 (0.30 against 0.34), and the graph-feature boosts change nothing measurable here
(the system predictor equals the prior alone). End to end, prediction is limited by the current
stage: the prior is only as good as the stage it is given.

![Next stage](../backend/eval/results/v1/charts/next_stage.png)

**Claims.** All 10 CONFIRMED claims on the test split are correct: 6 malicious-link claims (a
threat-intelligence verdict plus the local link heuristics) and 4 brand look-alike claims (the
look-alike heuristic plus the message naming the brand). Ten is a small sample: the 95 percent
Wilson interval for 10 of 10 is 0.72 to 1.00. INFERRED claims: 58 of 63 correct (0.92); the 5 wrong
ones are payment and coordinated-indicator claims on the two false-positive genuine messages and a
payment claim on a voucher scam that asks for no payment.

**Campaigns (golden fixtures, 30 cases).** With label propagation: pairwise precision 1.00, recall
1.00 (54 of 54 pairs). Without it: precision 0.52 at recall 1.00 (103 predicted pairs): the email
shared by one case of each task-scam ring fuses the two rings into one 14-case group, and label
propagation splits them back.

**Cross-case evidence.** Running the test messages in one workspace (D) gave the same answers as
one workspace each (D without cross-case) on every metric: the test messages share no identifier,
so the graph adds nothing on this set. That is a property of the data, not evidence against the
graph (see the campaign result and the golden `fake_job_hinglish` case).

**Latency** (offline: fixtures, rules backend, no LLM; this laptop under heavy memory pressure):
median 0.085 s, p95 0.25 s, maximum 0.68 s per investigation over the 61 test messages.

**UCI SMS Spam (English, binary).** Naive Bayes trained on UCI dev reaches F1 0.94 on UCI test and
the keyword filter 0.72; VAJRANEX reaches 0.19 (full system: precision 0.81, recall 0.11, accuracy
0.88). On the hand-labelled Indian test split the order reverses: VAJRANEX 0.89 (C 0.95), Naive
Bayes 0.63, keyword filter 0.43. VAJRANEX looks for fraud steps (payment, credentials,
impersonation, links, pressure), and most UCI spam is promotion ("free ringtones", "call to claim")
that asks for none of them. Neither result transfers to the other domain; the UCI number is
reported because the design asks for it, not as a measure of fraud detection.

## 11. Error analysis: ten real misses

Each miss was traced through the captured signals and claims of the full system on the test split.

| # | Item | What went wrong | Cause |
|---|---|---|---|
| 1 | `s-kyc-07` (Hindi, ATM PIN by SMS) | Scam rated Low | EVAL-1: the decision answers `threatens_consequence` 0.81 and `moves_off_platform` 0.81 are dropped by corroboration; no pattern covers the Hindi credential request ("एटीएम पिन और कार्ड नंबर ... एसएमएस करें") |
| 2 | `s-lot-03` (Hinglish "Jio lucky draw") | Scam rated Low | EVAL-1: `unrealistic_offer` 0.76 dropped; "inaam", "registration 5,500 abhi Paytm karo" are outside the pattern vocabulary |
| 3 | `s-lot-05` (Hindi Amazon voucher with a look-alike link) | Scam rated Low | The look-alike heuristic fired (High, 0.75) but no claim was made: the brand is written in Devanagari ("अमेज़न"), which brand detection does not read, so the look-alike claim lacks its brand mention; and a link heuristic alone makes no claim without a threat-intelligence verdict (this link is unlisted) |
| 4 | `s-kyc-06` (ICICI reward points, bit.ly link) | Scam rated Low | The shortener heuristic (0.5) makes no claim without a feed verdict; "Enter card details" is not a credential pattern; urgency answers are Low severity by design |
| 5 | `s-ele-03` (Hinglish MSEB bill, link, card details) | Scam rated Low | MSEB is not in the brand list, so no look-alike; "card details daalo" is not a credential pattern; the payment answer 0.61 is below the 0.75 signal band, so its claim has Low severity |
| 6 | `s-cry-05` (BitProfit "tax clearance payment") | Scam rated Low | Only the decision layer's payment answer (0.61) fired; answers below 0.75 carry Low severity, so the INFERRED claim at 0.61 cannot make the risk Medium |
| 7 | `g-bank-05` (genuine SBI credit-card statement) | Genuine rated High | "Total due ... Pay via YONO" reads as a payment request to the rules backend (0.79); a genuine bill reminder and a fee demand are lexically alike |
| 8 | `g-fam-04` (genuine Hinglish family chat about fees) | Genuine rated Medium | "last date" matches the English urgency pattern and "transfer kar dunga" the payment cue; keyword evidence has no notion of who asks whom |
| 9 | `s-kyc-03` (Hindi SBI KYC, look-alike link) | S4 not reached although a credential claim exists | Calibration: an INFERRED claim adds 0.6 x confidence to its stage; this one is 0.80, so 0.48 < 0.5. With the hand-set weights an INFERRED claim reaches its stage only at 0.84 or more, which also explains most missed S5 and S7 |
| 10 | `s-job-09` (OTP and bank details "for your salary") | S4 not reached, no credential claim | The OTP pattern allows at most three words between "share" and "OTP"; here seven intervene ("share your bank account number, IFSC and the OTP") |

Patterns across the misses:
- **Corroboration drops decision-layer evidence (EVAL-1):** causes 1 and 2, and most of the gap
  between D (recall 0.85) and C (0.95). Fixing it is the largest single gain available.
- **Vocabulary and proximity limits of the keyword rules** (Hindi credential requests, "card
  details", brand names in Devanagari, long-distance OTP requests): causes 1 to 5 and 10.
- **Local link evidence cannot raise risk on its own:** a look-alike or shortener heuristic needs a
  feed verdict or a recognised brand mention to become a claim (causes 3 and 4). This is deliberate
  (heuristics only corroborate), but it costs recall offline.
- **Hand-set stage weights** (cause 9): stage recall, not precision, is the weak side.
- **Genuine messages about money** (causes 7 and 8): the two false positives.

## 12. Threats to validity

- **Synthetic data.** Every hand-labelled message and sequence was written for this project by the
  people who built the rules. The rules may fit the authors' phrasing; real scams are noisier,
  longer and change quickly. The numbers describe behaviour on plausible Indian fraud messages,
  not field performance.
- **Small sizes.** 61 test messages, 50 next-stage points and 10 confirmed claims. One message is
  1.6 points of accuracy; differences of a few points between modes are within noise (C against D
  recall is 38 against 34 of 40 scams).
- **Hand-set priors and weights.** Stage weights, the reached threshold, the transition prior and
  the boosts are hand-set; one change (QA-29) was made on dev. Nothing was fitted, and the learned
  prior P1 does not exist yet.
- **Rules decision backend, not Laya.** The decision layer ran on its keyword rules backend, which
  shares the lexical family with the pattern rules and so can never confirm a claim. Laya or the
  LLM backend would be an independent family and could change B, C and D substantially. The
  planned decision-layer comparison (rules against Laya raw and calibrated, and the LLM) was not
  run: the Laya checkpoint does not fit the evaluation laptop's memory, and the LLM backend needs
  API keys. It stays future work (section 13).
- **No LLM.** LLM extraction, another independent family, was off for reproducibility.
- **Threat-intelligence fixtures.** C and D assume the feeds know half of the scam links
  (`ti_listing.json`). C's gain over B follows from that assumption; with live feeds it could be
  larger or smaller.
- **One labeller.** No second annotator, so no agreement figure; the stage guide in section 2.1 is
  the reference.
- **UCI is a different task.** English SMS spam from the 2000s, mostly promotion: it measures spam
  filtering, not fraud-stage detection.

## 13. Conclusions (for the project report)

1. **Detection.** On 61 held-out synthetic Indian messages in English, Hindi and Hinglish the full
   system detects scams with precision 0.94 and recall 0.85 (F1 0.89), against F1 0.43 for a keyword
   spam filter and 0.63 for a Naive Bayes classifier trained on English SMS spam. Each layer adds
   recall (pattern rules 0.63, plus the decision layer 0.83, plus threat intelligence 0.95) while
   precision stays between 0.94 and 0.96.
2. **The full system is not yet the best detector.** Corroboration currently discards strong
   decision-layer answers (EVAL-1), so its recall (0.85) is below the uncorroborated combination C
   (0.95). The fix is understood and measured on dev (F1 0.83 to 0.90) but needs a design decision,
   because its direct form creates a false positive on a benign golden case.
3. **What the system asserts with certainty holds.** All 10 CONFIRMED claims on the test split were
   correct, and every stage it marked as reached was correct. The cost is coverage: stage recall is
   low (macro F1 0.32) because the hand-set weights demand strong evidence.
4. **Next-stage prediction is bounded by stage classification.** Given the true current stage the
   transition prior reaches top-2 accuracy 0.64 (lifecycle baseline 0.44); end to end it falls to
   0.26 because the current stage is often missed.
5. **Campaign detection needs label propagation.** It raises pairwise precision from 0.52 to 1.00
   at unchanged recall on the golden fixtures.
6. **Fast and fully offline.** An offline investigation takes a median 0.085 s (p95 0.25 s) and
   needs no API key.
7. **Domain matters.** On English SMS spam a bag-of-words classifier wins clearly (F1 0.94 against
   0.19): the system detects fraud steps, not promotion, and should be judged on fraud data.

Recommended next steps: resolve EVAL-1; extend Hindi and Hinglish credential vocabulary and read
brand names in Devanagari; fit stage weights and the prior on a larger labelled set; repeat the
evaluation with the Laya backend and with the LLM on.

---

# 14. Evaluation v2 after EVAL-1

**How v2 was made, and why it is not a blind test.** v1 (sections 8 to 13) found EVAL-1 and
reported it. The fix was then chosen on the dev split (section 7.4), the configuration was frozen
(commit `b28593a`), and `just eval` was run on the test split exactly once. The test split was not
used while choosing, but the v1 test results had already been seen: section 11 traced two test
misses (`s-kyc-07`, `s-lot-03`) to `threatens_consequence`, `moves_off_platform` and
`unrealistic_offer` answers, the same three indicators the adopted rule admits. v2's test numbers
therefore check that the fix works as intended; they are not an unbiased estimate of the gain, and
a fresh held-out set would be needed for that. v1's files are kept unchanged in
`backend/eval/results/v1/` (and its dev run in `v1/dev/`); v2's are the main results in
`backend/eval/results/`. v2 was run once, so the byte-for-byte rerun check of v1 was not repeated.

**Headline (test split, 61 messages; scam = risk Medium or above).**

| Mode or baseline | v1 Precision | v1 Recall | v1 F1 | v1 UCI F1 | v2 Precision | v2 Recall | v2 F1 | v2 UCI F1 |
|---|---|---|---|---|---|---|---|---|
| A. Pattern rules only | 0.96 | 0.63 | 0.76 | 0.19 | 0.96 | 0.63 | 0.76 | 0.19 |
| B. A + decision layer (rules) | 0.94 | 0.83 | 0.88 | 0.25 | 0.94 | 0.83 | 0.88 | 0.25 |
| C. B + threat intelligence | 0.95 | 0.95 | 0.95 | 0.25 | 0.95 | 0.95 | 0.95 | 0.25 |
| D without cross-case | 0.94 | 0.85 | 0.89 | 0.19 | 0.95 | **0.90** | **0.92** | 0.25 |
| D. Full system | 0.94 | 0.85 | 0.89 | 0.19 | 0.95 | **0.90** | **0.92** | 0.25 |
| Keyword filter | 0.75 | 0.30 | 0.43 | 0.72 | 0.75 | 0.30 | 0.43 | 0.72 |
| Naive Bayes (trained on UCI dev) | 0.73 | 0.55 | 0.63 | 0.94 | 0.73 | 0.55 | 0.63 | 0.94 |

Unchanged in v2, as expected because the coordinated-indicators template names no stage and
modes A to C do not use corroboration: every number of modes A to C and the baselines; current
stage (scams) 0.30 and stages macro F1 0.32; next stage top-1 0.12 and top-2 0.26; campaigns;
CONFIRMED claims 10 of 10 correct and INFERRED 58 of 63.

**What changed (full system).**
- Two scams move from Low to Medium: `s-kyc-07` (Hindi ATM PIN request; section 11 cause 1) and
  `s-lot-03` (Hinglish "Jio lucky draw"; cause 2). Recall is 36 of 40 (v1: 34 of 40).
- No new false positive: still `g-bank-05` and `g-fam-04` (section 11 causes 7 and 8), so
  precision is 36 of 38.
- Risk of scams: Low 4, Medium 10, High 18, Critical 8 (v1: 6, 8, 18, 8). Genuine unchanged
  (Low 19, Medium 1, High 1).
- Per language (precision / recall / F1): English 0.94 / 0.89 / 0.92 (unchanged), Hindi
  1.00 / 0.90 / 0.95 (v1 1.00 / 0.80 / 0.89), Hinglish 0.91 / 0.91 / 0.91 (v1 0.90 / 0.82 / 0.86).
- Recall per scam type: KYC phishing 0.83 (v1 0.67), lottery 0.75 (v1 0.50); the others unchanged.
- The gap to mode C narrows from four scams to two: `s-kyc-06` and `s-lot-05`, where only a local
  link heuristic fired without a feed verdict (section 11 causes 3 and 4; heuristics alone do not
  make a claim, by design). The other two misses, `s-cry-05` and `s-ele-03`, are missed by C too.
- UCI SMS Spam (full system): F1 0.25 (v1 0.19), precision 0.78 (v1 0.81), recall 0.15 (v1
  0.11): 67 of 448 spam flagged (v1 48) and 19 of 2,896 ham flagged (v1 11). The admitted
  indicators also fire on English promotional "you have won" and "call now" messages, which are
  spam but mostly not fraud.
- Latency (same laptop, under memory pressure): median 0.098 s, p95 0.16 s, maximum 0.19 s per
  investigation.

**Conclusions updated.** Conclusion 1 now reads: the full system detects scams with precision 0.95
and recall 0.90 (F1 0.92). Conclusion 2 is resolved in part: corroboration no longer discards the
strong decision-layer answers that genuine senders rarely show; the remaining gap to C (0.90
against 0.95) is link heuristics without a feed verdict, which is a deliberate choice. Conclusions
3 to 7 are unchanged. The other next steps of section 13 stand.
