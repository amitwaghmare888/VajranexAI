"""Evaluation results (read-only): the headline table and the chart series of the latest run."""

from pydantic import BaseModel


class EvaluationRowOut(BaseModel):
    """One ablation mode or baseline. A None rate is "n/a" (zero denominator or not measured)."""

    key: str
    name: str
    precision: float | None
    recall: float | None
    f1: float | None
    accuracy: float | None
    current_stage_accuracy: float | None
    reached_macro_f1: float | None
    next_top1: float | None
    next_top2: float | None
    confirmed_correct: float | None
    uci_f1: float | None


class RiskCountsOut(BaseModel):
    label: str
    low: int
    medium: int
    high: int
    critical: int


class StageScoreOut(BaseModel):
    stage: str
    precision: float | None
    recall: float | None
    f1: float | None
    support: int


class NextStageScoreOut(BaseModel):
    name: str
    top1: float | None
    top2: float | None


class CampaignScoreOut(BaseModel):
    variant: str
    precision: float | None
    recall: float | None


class EvaluationOut(BaseModel):
    split: str
    seed: int
    messages: int
    scam: int
    genuine: int
    sequences: int | None
    prefixes: int | None
    uci_test_messages: int | None
    headline: list[EvaluationRowOut]
    risk: list[RiskCountsOut]
    stages: list[StageScoreOut]
    next_stage: list[NextStageScoreOut]
    campaigns: list[CampaignScoreOut]
    latency_median_s: float | None
    latency_p95_s: float | None
    notes: list[str]
