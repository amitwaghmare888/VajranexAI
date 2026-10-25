"""`/api/v1/evaluation`: the latest evaluation results (read-only)."""

from fastapi import APIRouter

from app.api.deps import CurrentPrincipal, EvaluationServiceDep
from app.api.v1.dto.evaluation import EvaluationOut

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


@router.get("")
def latest_evaluation(
    principal: CurrentPrincipal, evaluation: EvaluationServiceDep
) -> EvaluationOut:
    """Headline ablation and baseline table, risk distribution, stage and next-stage scores,
    campaign scores and latency from the latest `just eval` run. 404 when there is none."""
    return EvaluationOut.model_validate(evaluation.latest())
