# Session log: false positives on benign messages (0e)

Branch: `fix/benign-false-positives`, from `main` at `f7f84e2`. `main`, `.env`, `legacy_kavach/` and `.agents/` were not touched. Diagnosis ran offline (rules backend, no LLM) on scratch databases.

## 1. Diagnosis

Message: the genuine interview invite from Infoplus Systems via Naukri ("... There is no fee at any stage of our hiring process ...").

Scam patterns (`scam_patterns.scan`): **no hits**, score 0, LEGITIMATE.

Rules decision backend (PII-masked state, spans as character offsets):

| Answer | P | Cue that fired | Span |
|---|---|---|---|
| `requests_payment_or_fee` | 0.61 | payment keyword cue (0.6, negatable) | `fee` at 211, in "There is **no** fee". The old window only knew not/never/don't/mat/nahi/na, so "no" did not negate |
| `is_fraud_related` | 0.73 | noisy-OR of the payment answer (0.5 x 0.60) and the S1 direct cue (0.6) | `hiring` at 235 ("our hiring process") |
| every other noul | 0.03 | none | |

Resulting claims: `payment_request` INFERRED 0.61 (from `decide:requests_payment_or_fee`), `coordinated_scam_indicators` INFERRED 0.73 (from `decide:is_fraud_related`), `organization_named` CONTEXT (Naukri). The `payment_request` claim pulled in the claim action "Record the UPI IDs and account numbers ... for a beneficiary-account freeze request", and the template narrative leads with the first action, which is why the narrative advised a freeze although risk was LOW and the case has no account.

**"3 shared with other cases".** The `kg_writer` step message counted `shared_entities()`, which returned every MENTIONS target also mentioned by another case: organisations (Naukri, Infoplus Systems from LLM extraction) and people or roles (the LLM's "talent acquisition" Person entity). The corroborate node filtered those to real identifiers before making `identifier_reuse` claims, but the step message, `graph_features.shared_entity_count` and `cases.linked_case_count` did not, so any two cases naming the same job portal were "linked". Offline (no LLM) the same run shows 1 shared (Naukri).

## 2. Changes

| Area | Change |
|---|---|
| `app/tools/negation.py` (new) | One documented negation window shared by both detectors: a negator inside the match, in the 6 words before it, or a trailing negator in the 4 words after it, all within one clause. Clauses end at . ! ? ; , newline, danda and joining words (and, just, bas, ...). A conditional before the negation ("if you do not pay", "agar fee nahi bhari") keeps the cue. "no." is not a negation. |
| `app/tools/scam_patterns.py` | Payment and credential patterns skip negated matches and take the first non-negated one ("No registration fee. Pay 499" still hits `upfront_payment` on "Pay 499"). The old fixed-width `_NOT` lookbehind is gone. |
| `rules_patterns.py`, `rules_backend.py` | Uses the shared window. Hinglish and Hindi payment cues, the Hindi OTP cue and the bare credential mention are negatable. An amount that reports a finished transaction ("Rs 2,500 has been debited") or a balance ("Avl Bal Rs 18,240.55") is no payment cue. Neutral job words (job offer, HR from, hiring) moved to `STAGE_CONTEXT_CUES`: they shape the stage choice but are no longer fraud evidence alone. |
| `app/kg/store.py`, `sqlite_store.py` | `LINK_IDENTIFIER_TYPES` (Phone, Email, URL, Domain, Account, IP) in one place; `shared_entities()` returns only those, so the step message, graph feature, `linked_case_count` and reuse claims agree. The corroborate node and dashboard use the same constant. |
| `app/report/builder.py`, `actions.yaml`, `narrative.py` | At LOW risk with no account or UPI ID, actions are only `low_risk`: "No fraud indicators in this case need action." plus verifying the sender through the official channel. The template narrative states them instead of "First step". The LLM narrative prompt limits advice to the report's actions. An amount alone does not count as a payment identifier (nothing to freeze). |

## 3. Tests

- `tests/unit/tools/test_negation.py`: 13 negated forms (English, Hinglish, Hindi; payment, OTP and credential) fire neither patterns nor rules answers; 7 scams that deny a fee and then demand one, or threaten on non-payment, still fire; the clause bound and "no." abbreviation.
- `tests/integration/kg/test_sqlite_store.py`: two cases naming the same portal and role are not linked.
- `tests/unit/report/test_report.py`: LOW without payment identifiers gives no freeze, 1930 or reporting advice; LOW with a UPI ID keeps the full advice.
- `tests/unit/tools/test_identifiers.py`: masked account numbers (XX4417, ****4417, xxxx4417, "a/c no. XX4417") are not extracted as Account identifiers (they were not before either; the test pins it).
- `tests/golden/test_benign_trial_pack.py` with `benign_trial_pack/`: two bank debit alerts (a synthetic HDFC one and trial case 14), the interview invite and a Hinglish family chat, each run after an unrelated case naming Naukri and the other three. Each is LOW with no payment, credential, coordinated-indicator or reuse claim, a threat answer below the context band, no stage, no cross-case link, and the "no action needed" advice.

Trial case 14 ("... Avl Bal Rs 18,240.55 ...") first failed: the balance amount alone gave `requests_payment_or_fee` 0.47, a CONTEXT payment claim. Amounts after "Bal"/"Balance" are now excluded.

`/verify`: ruff, format, mypy, import contracts clean; backend 503 passed, 2 skipped (real Laya, Tesseract); frontend lint, typecheck, 128 tests passed. All earlier goldens pass unchanged.
