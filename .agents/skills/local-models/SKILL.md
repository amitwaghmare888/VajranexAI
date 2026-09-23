---
name: local-models
description: Use when training, loading or evaluating VAJRANEX local ML models (URL phishing classifier, scam text classifier, synthetic voice classifier, embeddings for similar cases). Do not use for LLM calls.
---

# Local Models (zero API cost, real metrics)

These make the system work offline and give measurable results for the report.

## Models
| Model | Data | Features | Algorithm | File |
|---|---|---|---|---|
| url_clf | PhishTank/OpenPhish phishing + Tranco benign | lexical: length, digits, subdomain depth, entropy, TLD, keywords (login, kyc, verify), IP-in-host, punycode, brand edit distance | LightGBM or LogisticRegression | ml/url_clf.py |
| text_clf | UCI SMS Spam + EMSCAD fraud postings + team-written Hinglish scams | TF-IDF word 1-2 + char 3-5 | LogisticRegression (calibrated) | ml/text_clf.py |
| audio_clf | ASVspoof 2019 LA subset (e.g. 2k bonafide + 2k spoof) | KAVACH 9 spectral features + MFCC means/stds | LogisticRegression or LightGBM | ml/audio_clf.py |
| embeddings | case summaries | sentence-transformers `all-MiniLM-L6-v2` (CPU) | cosine similarity | ml/embeddings.py |

## Rules
1. Training scripts in `ml/train_*.py`, fixed seed, save `ml/artifacts/<name>.joblib` plus `<name>.metrics.json` (precision, recall, F1, ROC-AUC on held-out split).
2. Commit small artifacts (<25 MB) so the app runs right after clone. Large datasets stay out of git.
3. Use `CalibratedClassifierCV` so outputs are usable as signal confidences.
4. Each model is wrapped as a tool emitting Signals with `family` = "ml_url", "ml_text", "ml_audio", separate from API-based families, so ML plus an external source can corroborate each other.
5. The audio model is labeled "synthetic-speech likelihood (heuristic, trained on ASVspoof)" in the UI, never "deepfake confirmed".
6. Models load once at startup (FastAPI lifespan), not per request.
