# Attribution

## KAVACH
Parts of VAJRANEX's analyzers (URL link analysis, spectral audio features, scam pattern rules, SIM swap simulation) are adapted from KAVACH by Shlok Shah (github.com/shlokkokk/kavach), used with the author's permission (obtained September 2026). The KAVACH code is re-implemented in Python; the original code is not redistributed in this repository.

Ported so far:
- `backend/app/tools/scam_patterns.py`: the twelve fallback patterns (weights, severities, 0 to 100 score, SCAM/SUSPICIOUS/LEGITIMATE cut-offs) and the company-name heuristic from KAVACH `backend/src/services/ai.service.js`. The Hinglish, Hindi, OTP, KYC and authority patterns, and the indicator and stage mapping, are VAJRANEX additions.
- `backend/app/tools/url_intel.py`: the shortener, suspicious-TLD and trusted-domain lists and the IP-host, `@`, punycode and phishing-keyword checks from KAVACH `backend/src/services/urlLinkAnalyzer.service.js`. The brand look-alike and subdomain checks, brand mentions and per-heuristic confidences are VAJRANEX additions; VAJRANEX does not resolve evidence domains itself.
- `backend/app/tools/telecom_sim.py`: the SIM swap demo sequence (SIM change, device switch, location jump, OTP flood), its risk-rule weights and the cumulative risk score from KAVACH `backend/src/services/simEventSimulator.js` and `backend/src/routes/simswap.routes.js`. VAJRANEX writes the events as timed evidence records marked simulated; KAVACH's carrier integrity scan is not ported.

## Models and datasets
- **UCI SMS Spam Collection** (Sprint 5 evaluation): T. A. Almeida, J. M. G. Hidalgo and A. Yamakami, "Contributions to the Study of SMS Spam Filtering: New Collection and Results", ACM DocEng 2011. UCI Machine Learning Repository, https://doi.org/10.24432/C5CC84, licensed CC BY 4.0. Downloaded by `just eval-data` into `data/public/uci_sms_spam/` (gitignored); never committed or redistributed. Used only for binary detection metrics and to train the Naive Bayes baseline.
- **Evaluation messages and sequences** (`backend/eval/data/`): written for this project, synthetic, every identifier invented; some reuse the project's own golden and trial texts.
- **scikit-learn** (BSD-3-Clause) and **matplotlib** (matplotlib licence, BSD-style): evaluation-only dependency group, never imported by the app.

Still to record as used: Laya (Convai Innovations, Apache 2.0), sentence-transformers model, EMSCAD, UCI SMS Spam Collection, PhishTank/OpenPhish, Tranco, ASVspoof. Record each license and citation.
