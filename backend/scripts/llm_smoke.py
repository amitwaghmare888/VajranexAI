"""Live smoke test of the OmniRoute gateway through `LlmClient.structured`.

Run: `uv --directory backend run python -m scripts.llm_smoke` (needs LLM_ENABLED=true and a
running OmniRoute). Uses synthetic text with fake identifiers and a throwaway cache database;
prints outcome, answering model, latency, tokens and cache use. Never prints the API key.
"""

import asyncio
import tempfile
from pathlib import Path

from pydantic import BaseModel, Field
from sqlmodel import SQLModel

from app.core.config import get_settings
from app.infra.cache import ResponseCache
from app.infra.database import create_db_engine
from app.infra.llm import LlmClient, LlmConfig, LlmResult
from app.repositories import models  # noqa: F401 - registers the tables

# Synthetic Hinglish scam message; the phone number and UPI ID are fake.
SCAM = (
    "Namaste sir, main SBI head office se bol raha hoon. Aapka KYC expire ho gaya hai, "
    "account aaj raat block ho jayega. Turant 9876500000 par call karo aur Rs 499 "
    "verification fee fakeverify@okaxis par bhejo."
)
FACTS = (
    "Case facts: a caller posing as a bank officer said the victim's KYC had expired, "
    "threatened to block the account the same night, gave a callback number and asked for a "
    "Rs 499 fee to a UPI ID. No money has been sent yet."
)


class ScamExtraction(BaseModel):
    summary: str = Field(description="one sentence in English")
    claimed_sender: str | None = Field(description="who the sender claims to be")
    tactics: list[str] = Field(description="pressure tactics used, short phrases")
    callback_number: str | None = Field(description="phone number to call, copied exactly")
    payment_destination: str | None = Field(description="UPI ID or account, copied exactly")


class Narrative(BaseModel):
    summary: str = Field(description="exactly two sentences for an investigator")


def _report(label: str, result: LlmResult[ScamExtraction] | LlmResult[Narrative]) -> None:
    meta = result.meta
    print(
        f"{label}: outcome={meta.outcome} model={meta.model} latency_ms={meta.latency_ms} "
        f"tokens={meta.prompt_tokens}/{meta.completion_tokens} attempts={meta.attempts} "
        f"validated_first_try={meta.validated_first_try} cache_hit={meta.cache_hit}"
    )
    if result.value is not None:
        print(f"  value: {result.value.model_dump_json()}")


async def main() -> None:
    settings = get_settings()
    config = LlmConfig.from_settings(settings)
    print(f"gateway={config.base_url} enabled={config.enabled} key_set={bool(config.api_key)}")
    with tempfile.TemporaryDirectory() as tmp:
        engine = create_db_engine(f"sqlite:///{(Path(tmp) / 'smoke.db').as_posix()}")
        SQLModel.metadata.create_all(engine)
        client = LlmClient(config, cache=ResponseCache(engine))
        try:
            task = "Extract who the sender claims to be, the tactics, callback and payment target."
            _report("extract", await client.structured(task, SCAM, ScamExtraction))
            _report("extract (repeat)", await client.structured(task, SCAM, ScamExtraction))
            narrate = "Write exactly two sentences summarising these case facts for an officer."
            _report(
                "narrate",
                await client.structured(narrate, FACTS, Narrative, combo=config.narrate_combo),
            )
        finally:
            await client.aclose()
            engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
