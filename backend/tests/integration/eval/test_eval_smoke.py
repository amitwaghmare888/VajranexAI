"""`just eval` end to end on a tiny sample (4 dev messages, 1 sequence, no UCI), offline, plus a
guard that the evaluation harness runs the same nodes as the app's pipeline."""

import json
from pathlib import Path

from app.core.config import Settings
from app.orchestrator.build import PipelineDeps, build_pipeline
from eval import charts, run
from eval.harness import Harness
from tests.helpers import fake_llm, rules_decisions


def test_harness_runs_the_app_pipeline_nodes_plus_capture(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, secret_key_file=tmp_path / "k", jwt_secret="x" * 40)
    deps = PipelineDeps(settings=settings, llm=fake_llm(None), decisions=rules_decisions())
    app_names = build_pipeline(deps, node_timeout_seconds=30).node_names

    harness = Harness(tmp_path / "h", None, "off")
    try:
        assert harness.pipeline.node_names == [*app_names, "capture"]
    finally:
        harness.engine.dispose()


def test_eval_runs_on_a_tiny_sample(tmp_path: Path) -> None:
    assert run.main(["--tiny", "--no-uci", "--out", str(tmp_path)]) == 0

    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["meta"]["tiny_sample"] is True
    assert summary["meta"]["messages"] == 4
    assert {r["key"] for r in summary["headline"]} >= {"A", "B", "C", "D", "keyword"}
    assert summary["sequences"]["sequences"] == 1
    assert summary["campaigns"]["with_label_propagation"]["precision"] == 1.0
    assert summary["uci"]["status"] == "not run"
    for name in ("headline.csv", "items.csv", "claims.csv", "sequences.csv", "latency.json"):
        assert (tmp_path / name).is_file(), name
    if charts.available():  # the eval dependency group is installed
        assert (tmp_path / "charts" / "detection_ablation.png").is_file()


def test_eval_output_is_deterministic(tmp_path: Path) -> None:
    first, second = tmp_path / "1", tmp_path / "2"
    run.main(["--tiny", "--no-uci", "--out", str(first)])
    run.main(["--tiny", "--no-uci", "--out", str(second)])

    for name in ("summary.json", "headline.csv", "items.csv", "claims.csv", "sequences.csv"):
        assert (first / name).read_bytes() == (second / name).read_bytes(), name
