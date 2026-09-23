---
description: Run the evaluation and ablation suite on the test split
---
1. Read the `evaluation-testing` skill.
2. `cd eval && python run_eval.py --split test --mode isolated`
3. `python run_eval.py --split test --mode kg_no_crosscase`
4. `python run_eval.py --split test --mode full`
5. `python summarize.py` to produce `eval/results/summary.md` with tables for the report.
