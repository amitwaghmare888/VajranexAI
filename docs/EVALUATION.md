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

Filled in during the run (QA-29 and any bug found by the evaluation), each with before and after
dev numbers and a test.
