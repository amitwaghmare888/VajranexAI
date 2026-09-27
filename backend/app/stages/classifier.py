"""Current-stage classification and next-stage prediction. Deterministic, no LLM.

Configuration (weights, threshold, prior matrix, boosts) lives in `stages/config.yaml`.
"""

from collections.abc import Sequence
from functools import cache
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]
from pydantic import BaseModel, Field, model_validator

from app.core.schemas import ClaimStatus, StageAssessment, StageHint, StageId, StagePrediction
from app.stages.taxonomy import ORDER, STAGES, stage_name

CONFIG_FILE = Path(__file__).with_name("config.yaml")
_ROW_TOLERANCE = 1e-6


class Boost(BaseModel):
    stage: StageId
    factor: float = Field(gt=0)
    reason: str
    feature: str | None = None
    claim: str | None = None


class StageConfig(BaseModel):
    reached_threshold: float
    hint_weight: float
    claim_weights: dict[ClaimStatus, float]
    lambda_: float
    top_k: int
    prior: dict[StageId, dict[StageId, float]]
    boosts: list[Boost]

    @model_validator(mode="after")
    def _rows_sum_to_one(self) -> "StageConfig":
        for stage, row in self.prior.items():
            if abs(sum(row.values()) - 1) > _ROW_TOLERANCE:
                raise ValueError(f"prior row {stage} does not sum to 1")
        return self


@cache
def load_config(path: Path = CONFIG_FILE) -> StageConfig:
    raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    classification, prediction = raw["classification"], raw["prediction"]
    return StageConfig(
        reached_threshold=classification["reached_threshold"],
        hint_weight=classification["hint_weight"],
        claim_weights=classification["claim_weights"],
        lambda_=prediction["lambda"],
        top_k=prediction["top_k"],
        prior=prediction["prior"],
        boosts=prediction["boosts"],
    )


class StagedClaim(BaseModel):
    """What the classifier needs of a claim."""

    stage: StageId
    status: ClaimStatus
    confidence: float
    artifact_ids: list[str]


def classify(
    hints: Sequence[StageHint], claims: Sequence[StagedClaim], config: StageConfig | None = None
) -> StageAssessment:
    """Score every stage, mark reached ones, and pick the latest reached in lifecycle order."""
    config = config or load_config()
    scores: dict[str, float] = {}
    evidence: dict[str, list[str]] = {}
    # A claim subsumes the hints it was built from: a hint whose artifacts all support a claim
    # of the same stage is not counted a second time.
    claimed: dict[str, set[str]] = {}
    for claim in claims:
        claimed.setdefault(claim.stage, set()).update(claim.artifact_ids)
    for hint in hints:
        if set(hint.artifact_ids) <= claimed.get(hint.stage, set()):
            continue
        scores[hint.stage] = scores.get(hint.stage, 0.0) + config.hint_weight * hint.confidence
        evidence.setdefault(hint.stage, []).extend(hint.artifact_ids)
    for claim in claims:
        weight = config.claim_weights[claim.status]
        scores[claim.stage] = scores.get(claim.stage, 0.0) + weight * claim.confidence
        evidence.setdefault(claim.stage, []).extend(claim.artifact_ids)
    reached: list[StageId] = [
        stage.id for stage in STAGES if scores.get(stage.id, 0.0) >= config.reached_threshold
    ]
    current = reached[-1] if reached else None
    return StageAssessment(
        current=current,
        confidence=round(min(1.0, scores.get(current, 0.0)), 2) if current else 0.0,
        reached=reached,
        scores={k: round(v, 2) for k, v in sorted(scores.items(), key=lambda kv: ORDER[kv[0]])},
        evidence_per_stage={k: sorted(set(v)) for k, v in evidence.items()},
    )


def predict_next(
    current: StageId | None,
    features: dict[str, float],
    claim_templates: set[str],
    config: StageConfig | None = None,
) -> list[StagePrediction]:
    """Top-k likely next stages from the prior row of `current`, adjusted by boosts."""
    config = config or load_config()
    if current is None or current not in config.prior:
        return []
    row = dict(config.prior[current])
    reasons: dict[str, list[str]] = {
        stage: [f"Typical after {stage_name(current)} (prior {p:.2f})"] for stage, p in row.items()
    }
    for boost in config.boosts:
        active = (boost.feature and features.get(boost.feature, 0.0) > 0) or (
            boost.claim and boost.claim in claim_templates
        )
        if active and boost.stage in row:
            row[boost.stage] *= boost.factor
            reasons[boost.stage].append(boost.reason)
    total = sum(row.values())
    ranked = sorted(row.items(), key=lambda kv: (-kv[1], ORDER[kv[0]]))[: config.top_k]
    return [
        StagePrediction(stage=stage, probability=round(p / total, 2), because=reasons[stage])
        for stage, p in ranked
    ]
