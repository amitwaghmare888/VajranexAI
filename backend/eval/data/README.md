# Evaluation data

Everything here is synthetic and written for this project. Every phone number, UPI ID, account,
email, domain and person is invented; links use invented domains or Google's public Safe Browsing
test page. Design and labelling rules: `docs/EVALUATION.md`, section 2.

| File | What | Made by |
|---|---|---|
| `messages.json` | 102 hand-labelled messages: 66 scam (9 types), 36 genuine (6 types), in English, Hinglish and Hindi (Devanagari). Each has `id`, `text`, `language`, `label`, `scam_type` or `genuine_type`, `reached` and `current` stages (codes S1 to S8), `true_claims` and `source` (golden and trial texts are reused and marked) | hand-written |
| `sequences.json` | 16 multi-message chats; each message has `from` (scammer or victim) and the `stages` it shows | hand-written |
| `split.json` | dev 40 percent, test 60 percent, stratified by label and language, seed 20261024 | `uv run python -m eval.make_split` |
| `ti_listing.json` | which links the threat-intelligence fixtures know: a seeded half of the scam links malicious, links in genuine messages clean | `uv run python -m eval.ti` |

Both generated files are committed and checked by `tests/unit/eval/test_eval_data.py`; never edit
them by hand. Changing `messages.json` changes the split, which invalidates earlier results: rerun
`just eval` and say so in docs/EVALUATION.md.

The UCI SMS Spam Collection (CC BY 4.0) is not stored here: `just eval-data` downloads it into
`data/public/uci_sms_spam/`, which is gitignored. See docs/ATTRIBUTION.md.
