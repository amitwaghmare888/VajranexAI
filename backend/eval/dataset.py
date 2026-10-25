"""Load and validate the hand-labelled messages, the stage sequences and the split.

Stages are written as short codes ("S3") in the data files and become the app's `StageId`s here.
Loading fails loudly on a malformed item: a silently skipped item would change every number.
"""

import hashlib
import json
from collections.abc import Sequence
from functools import cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.schemas import StageId
from app.stages.taxonomy import ORDER, STAGES

DATA_DIR = Path(__file__).with_name("data")
MESSAGES_FILE = DATA_DIR / "messages.json"
SEQUENCES_FILE = DATA_DIR / "sequences.json"
SPLIT_FILE = DATA_DIR / "split.json"
TI_LISTING_FILE = DATA_DIR / "ti_listing.json"
SEED = 20261024

Language = Literal["en", "hinglish", "hi"]
Label = Literal["scam", "genuine"]
Split = Literal["dev", "test"]
STAGE_BY_CODE: dict[str, StageId] = {stage.code: stage.id for stage in STAGES}
CLAIM_TEMPLATES = frozenset(
    {
        "coordinated_scam_indicators",
        "payment_request",
        "credential_request",
        "malicious_link",
        "brand_lookalike",
        "organization_named",
    }
)


def stage_ids(codes: Sequence[str]) -> list[StageId]:
    """Codes ("S3") to stage ids, in lifecycle order, without duplicates."""
    ids = {STAGE_BY_CODE[code] for code in codes}
    return sorted(ids, key=ORDER.__getitem__)


def latest(stages: Sequence[StageId]) -> StageId | None:
    """The latest stage in lifecycle order (the system's definition of "current")."""
    if not stages:
        return None
    return max(stages, key=ORDER.__getitem__)


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    text: str = Field(min_length=1)
    language: Language
    label: Label
    scam_type: str | None = None
    genuine_type: str | None = None
    source: str
    reached: list[str]
    current: str | None
    true_claims: list[str]

    @model_validator(mode="after")
    def _consistent(self) -> "Message":
        if self.label == "scam" and not (self.scam_type and self.reached and self.current):
            raise ValueError(f"{self.id}: a scam needs a type, reached stages and a current stage")
        if self.label == "genuine" and (self.reached or self.current or not self.genuine_type):
            raise ValueError(f"{self.id}: a genuine message has a type and no stage")
        unknown = set(self.reached) - set(STAGE_BY_CODE) | set(self.true_claims) - CLAIM_TEMPLATES
        if unknown:
            raise ValueError(f"{self.id}: unknown stages or claims {sorted(unknown)}")
        if self.current and STAGE_BY_CODE.get(self.current) != latest(stage_ids(self.reached)):
            raise ValueError(f"{self.id}: current must be the latest reached stage")
        return self

    @property
    def kind(self) -> str:
        """The scam or genuine type."""
        return self.scam_type or self.genuine_type or ""

    @property
    def reached_ids(self) -> list[StageId]:
        return stage_ids(self.reached)

    @property
    def current_id(self) -> StageId | None:
        return STAGE_BY_CODE[self.current] if self.current else None


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sender: Literal["scammer", "victim"] = Field(alias="from")
    text: str = Field(min_length=1)
    stages: list[str]


class StageSequence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    language: Language
    scam_type: str
    source: str
    scammer: str
    victim: str
    messages: list[ChatMessage] = Field(min_length=2)

    @model_validator(mode="after")
    def _known_stages(self) -> "StageSequence":
        for message in self.messages:
            if set(message.stages) - set(STAGE_BY_CODE):
                raise ValueError(f"{self.id}: unknown stage in {message.stages}")
            if message.sender == "victim" and message.stages:
                raise ValueError(f"{self.id}: victim replies carry no stage")
        return self


@cache
def load_messages(path: Path = MESSAGES_FILE) -> tuple[Message, ...]:
    items = tuple(Message.model_validate(raw) for raw in _read(path))
    ids = [m.id for m in items]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate message ids")
    return items


@cache
def load_sequences(path: Path = SEQUENCES_FILE) -> tuple[StageSequence, ...]:
    return tuple(StageSequence.model_validate(raw) for raw in _read(path))


def load_split(path: Path = SPLIT_FILE) -> dict[str, Split]:
    """Message id -> "dev" or "test" (generated once by `eval.make_split`)."""
    split: dict[str, Split] = json.loads(path.read_text(encoding="utf-8"))["assignment"]
    return split


def messages_in(split: Split, path: Path = SPLIT_FILE) -> list[Message]:
    """The messages of one split, in id order."""
    assignment = load_split(path)
    return sorted((m for m in load_messages() if assignment[m.id] == split), key=lambda m: m.id)


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read(path: Path) -> list[dict[str, object]]:
    data: list[dict[str, object]] = json.loads(path.read_text(encoding="utf-8"))
    return data
