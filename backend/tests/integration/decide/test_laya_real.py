"""Real Laya checkpoint on CPU. Opt-in: needs the `ml` group and a one-time ~650 MB download.

Run with (PowerShell):
    $env:LAYA_INTEGRATION = "1"; uv --directory backend run pytest -s tests/integration/decide
"""

import os
import time

import pytest

from app.core.config import Settings
from app.decide.backends.laya_backend import load_laya_backend
from app.decide.backends.rules_backend import RulesBackend
from app.decide.questions import FRAUD_RELATED_ID, QUESTION_SET
from app.decide.service import DecisionService

pytestmark = pytest.mark.skipif(
    os.environ.get("LAYA_INTEGRATION") != "1", reason="set LAYA_INTEGRATION=1 to load real Laya"
)

SAMPLES = {
    "hinglish_otp_scam": "Bhai OTP bata do jaldi, galti se tumhare number pe aa gaya.",
    "hindi_kyc_scam": "आपका बैंक खाता बंद हो जाएगा। तुरंत केवाईसी अपडेट करें, इस लिंक पर क्लिक करें",
    "english_benign": "Mom, I'll be late for dinner, the meeting ran over.",
}


async def test_real_laya_answers_the_question_set() -> None:
    settings = Settings(_env_file=None)
    started = time.perf_counter()
    backend = load_laya_backend(
        settings.laya_checkpoint, settings.laya_revision, settings.laya_device
    )
    load_seconds = time.perf_counter() - started
    service = DecisionService(backend, fallback=RulesBackend())
    print(f"\nlaya load: {load_seconds:.1f} s ({backend.model} @ {backend.revision})")

    for name, text in SAMPLES.items():
        result = await service.decide(text)

        assert result.backend == "laya"
        assert result.fallback_from is None
        assert set(result.answers) == {q.id for q in QUESTION_SET}
        top_nouls = sorted(
            ((a.probability, qid) for qid, a in result.answers.items() if a.kind == "noul"),
            reverse=True,
        )[:3]
        print(
            f"{name}: {result.latency_ms:.0f} ms, stage={result.answers['stage'].value} "
            f"({result.answers['stage'].probability:.2f}), "
            f"fraud={result.answers[FRAUD_RELATED_ID].probability:.2f}, "
            f"intensity={result.answers['manipulation_intensity'].value}, "
            f"top={[(qid, round(p, 2)) for p, qid in top_nouls]}"
        )
