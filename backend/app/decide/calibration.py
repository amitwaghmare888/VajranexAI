"""Per-question calibration of decision probabilities (Platt-style bias and temperature).

Raw model probabilities can be badly off on a new domain, so every answer passes through
`Calibration.apply` before any threshold (see the jev-decision-layer skill):

- noul:          p' = sigmoid(logit(p) / T + b)
- choice/score:  p'_i proportional to exp(log(p_i) / T + b_i)

Parameters are fitted on the dev split and stored in `app/decide/calibration.json` together
with the model and revision they were fitted for. They only apply to that model and revision;
anything else (and a missing file) gets the identity transform.
"""

import json
import math
from pathlib import Path

import structlog
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.decide.types import Answer, choice_answer, noul_answer, score_answer

logger = structlog.get_logger(__name__)

CALIBRATION_FILE = Path(__file__).with_name("calibration.json")
_EPSILON = 1e-6  # keeps logit/log finite for probabilities of exactly 0 or 1


class QuestionCalibration(BaseModel):
    """Fitted parameters for one question. The defaults are the identity transform."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    temperature: float = Field(default=1.0, gt=0)
    bias: float = 0.0  # noul only
    option_bias: dict[str, float] = Field(default_factory=dict)  # choice/score, by option key


class CalibrationFile(BaseModel):
    """On-disk format of `calibration.json`."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    version: str
    model: str
    revision: str
    dataset_sha256: str | None = None
    questions: dict[str, QuestionCalibration] = Field(default_factory=dict)


class Calibration:
    """Applies fitted parameters to answers of the model and revision they were fitted for."""

    def __init__(self, fitted: CalibrationFile | None = None) -> None:
        self._fitted = fitted

    @classmethod
    def identity(cls) -> "Calibration":
        return cls(None)

    @classmethod
    def load(cls, path: Path = CALIBRATION_FILE) -> "Calibration":
        """Read `path`; a missing or malformed file gives the identity (malformed is logged)."""
        if not path.exists():
            return cls.identity()
        try:
            return cls(CalibrationFile.model_validate(json.loads(path.read_text("utf-8"))))
        except (ValueError, ValidationError) as exc:
            logger.warning("calibration_file_invalid", path=path.name, error=type(exc).__name__)
            return cls.identity()

    def version_for(self, model: str | None, revision: str | None) -> str | None:
        """Calibration version used for this model and revision, or None (identity)."""
        if self._fitted is None or (model, revision) != (
            self._fitted.model,
            self._fitted.revision,
        ):
            return None
        return self._fitted.version

    def apply(self, answer: Answer, model: str | None, revision: str | None) -> Answer:
        """Return the calibrated answer, or `answer` unchanged when no parameters apply."""
        if self.version_for(model, revision) is None or self._fitted is None:
            return answer
        params = self._fitted.questions.get(answer.question_id)
        if params is None:
            return answer
        return calibrate(answer, params)


def calibrate(answer: Answer, params: QuestionCalibration) -> Answer:
    """Apply one question's parameters to `answer` (see the module docstring for the maths)."""
    t = params.temperature
    if answer.kind == "noul":
        p = min(1 - _EPSILON, max(_EPSILON, answer.probabilities["true"]))
        z = math.log(p / (1 - p)) / t + params.bias
        result = noul_answer(answer.question_id, 1 / (1 + math.exp(-z)))
    else:
        logits = {
            key: math.log(max(_EPSILON, p)) / t + params.option_bias.get(key, 0.0)
            for key, p in answer.probabilities.items()
        }
        top = max(logits.values())
        weights = {key: math.exp(z - top) for key, z in logits.items()}
        if answer.kind == "choice":
            result = choice_answer(answer.question_id, weights)
        else:
            ordered = [weights[str(level)] for level in range(len(weights))]
            result = score_answer(answer.question_id, ordered)
    return result.model_copy(update={"calibrated": True, "self_reported": answer.self_reported})
