"""The VAJRANEX fraud lifecycle, S1 to S8 (fraud-stage-prediction skill).

These are the project's own stages. ATT&CK IDs are reference vocabulary, not a claim that
ATT&CK defines fraud stages. Labels mirror `frontend/src/shared/config/fraud.ts`.
"""

from dataclasses import dataclass

from app.core.schemas import StageId


@dataclass(frozen=True, slots=True)
class Stage:
    id: StageId
    code: str
    name: str
    mitre_ids: tuple[str, ...]


STAGES: tuple[Stage, ...] = (
    Stage("S1_INITIAL_CONTACT", "S1", "Initial contact", ("T1598",)),
    Stage("S2_SOCIAL_ENGINEERING", "S2", "Social engineering", ("T1656",)),
    Stage("S3_PHISHING_DELIVERY", "S3", "Phishing delivery", ("T1566",)),
    Stage("S4_CREDENTIAL_HARVEST", "S4", "Credential harvest", ("T1598", "T1111")),
    Stage("S5_IMPERSONATION", "S5", "Impersonation", ("T1656",)),
    Stage("S6_ACCOUNT_TAKEOVER", "S6", "Account takeover", ("T1451", "T1078")),
    Stage("S7_FINANCIAL_EXPLOITATION", "S7", "Financial exploitation", ("T1657",)),
    Stage("S8_MONEY_MOVEMENT", "S8", "Money movement", ("T1657",)),
)
BY_ID: dict[str, Stage] = {stage.id: stage for stage in STAGES}
ORDER: dict[str, int] = {stage.id: index for index, stage in enumerate(STAGES)}


def stage_name(stage_id: str) -> str:
    return BY_ID[stage_id].name
