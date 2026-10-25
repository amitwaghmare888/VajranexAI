# Session log: evaluation

## EVAL-1 fix and evaluation v2 (2026-10-25)

Branch `fix/eval-1-decision-signals`, from `main` at `d96d9dc`. `.env`, `legacy_kavach/` and
`.agents/` were not touched. The task spec was the plan.

- **Cause** (docs/EVALUATION.md, 7.2): `coordinated_scam_indicators` read only
  `decide:is_fraud_related`, so the other strong decision-layer answers were recorded and then
  dropped by corroboration.
- **Choosing on dev only.** `eval/tune_decision.py` investigates the 41 dev messages and the
  benign trial pack once, then rebuilds the coordinated claim under each candidate from the
  captured signals. Its "before" row reproduces v1 and the adopted row reproduces the pipeline's
  own risk on every dev item (checked in the script). Candidates 1 to 5 all tie on dev (precision
  0.92, recall 0.88, F1 0.90, the same two existing false positives, pack passes); the direct fix
  fails the pack. The narrowest, candidate 5, was adopted: `threatens_consequence`,
  `moves_off_platform` and `unrealistic_offer` count at 0.75 or more. Table and reasons:
  EVALUATION.md 7.4.
- **Test first.** `tests/golden/test_decision_indicators.py` failed on the three dev misses before
  the fix (the two bank alerts passed), and passes after it; three corroboration unit tests were
  added. Corroboration engine version 2 to 3.
- **Freeze, then one test run.** Configuration frozen at `b28593a`; 7.4 committed before the run.
  v1 results moved unchanged to `eval/results/v1/` (dev run outputs to `v1/dev/`; the dev tuning
  files stay in `results/dev/` where sections 7.1 and 7.4 cite them). Free memory was 0.46 GB
  before the run; BLAS threads pinned to 1. `just eval` ran once on the test split (exit 0).
- **v2 result:** full system precision 0.95, recall 0.90, F1 0.92 (v1 0.94, 0.85, 0.89); the two
  recovered test scams are `s-kyc-07` and `s-lot-03`; no new false positive; modes A to C, stages,
  next stage, campaigns and claim correctness unchanged; UCI F1 0.25 (v1 0.19) with 19 ham flagged
  (v1 11). EVALUATION.md section 14 has the side-by-side table and the note that the rule was
  chosen after v1's test results were seen.
- **Docs edits outside 7.4 and 14:** a pointer line under 7.2 and under the Results heading, and
  the four chart links of sections 9 and 10 now point to `results/v1/charts/`, so v1's text keeps
  showing v1's figures. No other wording in sections 1 to 13 changed.
- **Settings Evaluation section:** it reads `summary.json`, so it shows v2 with no frontend change;
  the run's `notes` (listed on the page) now carry the v2 provenance line.
- **Gates**, each its own command: backend ruff, format, mypy (`app`, `eval`), import contracts
  (4 kept), pytest with `USE_FIXTURES=true` 597 passed, 2 skipped (real Laya, Tesseract); frontend
  eslint, tsc, Vitest (at most 2 workers) 214 passed in 43 files. No server was started in this
  session; no evaluation or test process was left running.
- **Correction (frontend count).** This log and PR #17 first said 209 tests in 41 files. That came
  from one disturbed Vitest run: it was wrapped in `timeout 900` and piped through `grep`, which
  hid its exit status and everything but the summary, and it took about 7.5 hours of wall-clock
  time instead of 2 to 4 minutes, under memory pressure. The exact reason two files are missing
  from its summary could not be recovered from the kept output (a run killed by `timeout` prints
  no summary at all, checked). The branch changes no frontend file. A clean run with a per-file
  JSON report gives 43 files and 214 tests, all passed, none skipped, todo or failed, the same as
  `main`; `vitest list` collects all 43 tracked test files. Nothing was missing from the code.
