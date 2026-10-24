"""`GET /api/v1/evaluation`: the latest `just eval` results, read-only, for signed-in users."""

import json
import shutil
from pathlib import Path

import pytest

from app.core.config import BACKEND_ROOT, Settings
from tests.integration.conftest import ApiClient, UserFactory

COMMITTED = BACKEND_ROOT / "eval" / "results"


@pytest.fixture
def settings(settings: Settings, tmp_path: Path) -> Settings:
    return settings.model_copy(update={"eval_results_dir": tmp_path / "results"})


def _signed_in(api: ApiClient, make_user: UserFactory) -> None:
    user = make_user("viewer@example.com", role="viewer")
    assert api.login(user.email).status_code == 200


def test_requires_a_session(api: ApiClient) -> None:
    assert api.get("/api/v1/evaluation").status_code == 401


def test_no_results_is_a_404_with_the_command_to_run(
    api: ApiClient, make_user: UserFactory
) -> None:
    _signed_in(api, make_user)

    response = api.get("/api/v1/evaluation")

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"
    assert "just eval" in response.json()["detail"]


def test_an_incomplete_results_file_is_a_404(
    api: ApiClient, make_user: UserFactory, settings: Settings
) -> None:
    settings.eval_results_dir.mkdir(parents=True)
    (settings.eval_results_dir / "summary.json").write_text('{"meta": {}}', encoding="utf-8")
    _signed_in(api, make_user)

    assert api.get("/api/v1/evaluation").status_code == 404


@pytest.mark.skipif(
    not (COMMITTED / "summary.json").is_file(), reason="no committed evaluation results"
)
def test_the_committed_results_are_served(
    api: ApiClient, make_user: UserFactory, settings: Settings
) -> None:
    shutil.copytree(COMMITTED, settings.eval_results_dir)
    summary = json.loads((COMMITTED / "summary.json").read_text(encoding="utf-8"))
    _signed_in(api, make_user)

    body = api.get("/api/v1/evaluation").json()

    assert body["split"] == "test"
    assert body["messages"] == summary["meta"]["messages"]
    assert [row["key"] for row in body["headline"]][:5] == ["A", "B", "C", "D_isolated", "D"]
    assert {r["label"] for r in body["risk"]} == {"scam", "genuine"}
    assert len(body["stages"]) == 8
    assert body["campaigns"][0]["variant"] == "With label propagation"
    assert body["latency_median_s"] is not None
