"""Golden campaign fixtures: synthetic cases with planted shared identifiers and reworded scam
templates. All identifiers are invented. `truth` names the planted campaign (None: no campaign).

- TECHNOVA (4): fake job offer; cases share a phone, a UPI ID and the domain in pairs and use
  reworded copies of one message.
- BITPROFIT (3): crypto "investment"; linked by the domain and a support email only (different
  wording).
- KYC (3): bank KYC SMS; no shared identifier at all, linked by text only.
- TASK_A and TASK_B (7 each): two task-scam rings, each sharing one phone (A) or one UPI ID (B);
  one A case and one B case share an email, which fuses them into a 14-case component that label
  propagation must split back into the two rings.
- Singletons (3): unrelated scams with their own identifiers and wording.
- Benign (3, LOW risk): genuine interview invites naming the same job portal with the same
  template text; one also names the TechNova phone (a victim asking whether it is genuine). None
  may join a campaign.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class FixtureCase:
    case_id: str
    truth: str | None
    risk: str
    identifiers: tuple[str, ...]
    text: str


TECHNOVA_PHONE = "Phone:+919876543210"
TECHNOVA_UPI = "Account:hr.technova@okaxis"
TECHNOVA_DOMAIN = "Domain:technova-careers.in"

TECHNOVA = [
    FixtureCase(
        "tn-1",
        "TECHNOVA",
        "HIGH",
        (TECHNOVA_PHONE,),
        "Congratulations! You are selected for the Data Entry Executive role at TechNova "
        "Solutions Pvt Ltd. Work from home, salary 35000 monthly. Pay the refundable "
        "registration fee to confirm your joining. Contact HR on WhatsApp.",
    ),
    FixtureCase(
        "tn-2",
        "TECHNOVA",
        "CRITICAL",
        (TECHNOVA_PHONE, TECHNOVA_UPI),
        "Congratulations, you have been selected for Data Entry Executive at TechNova Solutions "
        "Pvt Ltd. Work from home with monthly salary 35000. Confirm joining by paying the "
        "refundable registration fee today to our HR team.",
    ),
    FixtureCase(
        "tn-3",
        "TECHNOVA",
        "HIGH",
        (TECHNOVA_UPI, TECHNOVA_DOMAIN),
        "Selected candidate: TechNova Solutions Data Entry Executive, work from home. Joining "
        "is confirmed after the refundable registration fee is paid. Salary 35000 per month.",
    ),
    FixtureCase(
        "tn-4",
        "TECHNOVA",
        "MEDIUM",
        (TECHNOVA_DOMAIN,),
        "Offer letter from TechNova Solutions Pvt Ltd for the Data Entry Executive post, work "
        "from home. Pay the registration fee (refundable) to confirm joining. Monthly salary "
        "35000.",
    ),
]

BITPROFIT = [
    FixtureCase(
        "bp-1",
        "BITPROFIT",
        "CRITICAL",
        ("Domain:bitprofit-india.xyz",),
        "Earn 3 percent daily profit with BitProfit India crypto trading. Deposit to start and "
        "withdraw anytime. Limited slots, offer ends tonight.",
    ),
    FixtureCase(
        "bp-2",
        "BITPROFIT",
        "HIGH",
        ("Domain:bitprofit-india.xyz", "Email:support@bitprofit-india.xyz"),
        "Your BitProfit wallet shows a pending bonus. Complete the tax clearance payment to "
        "release your funds within one hour.",
    ),
    FixtureCase(
        "bp-3",
        "BITPROFIT",
        "HIGH",
        ("Email:support@bitprofit-india.xyz",),
        "Account frozen by the exchange compliance desk. Send the unlock charge to recover "
        "your trading balance, otherwise it will be forfeited.",
    ),
]

KYC = [
    FixtureCase(
        "kyc-1",
        "KYC",
        "HIGH",
        ("URL:http://sbi-kyc-upd.in/a",),
        "Dear customer your SBI YONO account will be blocked today. Update your PAN card KYC "
        "immediately by clicking the link below to avoid suspension.",
    ),
    FixtureCase(
        "kyc-2",
        "KYC",
        "HIGH",
        ("URL:http://yono-kyc-verify.co/b",),
        "SBI YONO account blocked today! Update PAN card KYC immediately using the link to "
        "avoid suspension of your account.",
    ),
    FixtureCase(
        "kyc-3",
        "KYC",
        "MEDIUM",
        ("URL:http://sbi-pan-link.info/c",),
        "Your YONO SBI account will be suspended. Update the PAN card KYC immediately at the "
        "link below or your account will be blocked today.",
    ),
]

TASK_A_TEXT = (
    "Part time job: like YouTube videos and earn 50 rupees per like. Join our Telegram group, "
    "complete the prepaid merchant task and get commission."
)
TASK_B_TEXT = (
    "Hotel review assignment: rate restaurants on Google Maps, each five star review pays "
    "salary bonus after the recharge level is unlocked."
)


def _ring(prefix: str, truth: str, shared: str, text: str) -> list[FixtureCase]:
    return [
        FixtureCase(f"{prefix}-{i}", truth, "HIGH", (shared,), f"{text} Reference {prefix}{i}.")
        for i in range(1, 8)
    ]


TASK_A = _ring("ta", "TASK_A", "Phone:+919000011111", TASK_A_TEXT)
TASK_B = _ring("tb", "TASK_B", "Account:review.pay@ybl", TASK_B_TEXT)
BRIDGE_EMAIL = "Email:ops.team@taskmail.co"
TASK_A[0] = FixtureCase(
    "ta-1", "TASK_A", "HIGH", (TASK_A[0].identifiers[0], BRIDGE_EMAIL), TASK_A[0].text
)
TASK_B[0] = FixtureCase(
    "tb-1", "TASK_B", "HIGH", (TASK_B[0].identifiers[0], BRIDGE_EMAIL), TASK_B[0].text
)

SINGLETONS = [
    FixtureCase(
        "s-1",
        None,
        "HIGH",
        ("Phone:+919111122222",),
        "Customs officer here: your parcel from Dubai holds illegal items. Pay the clearance "
        "penalty or face arrest.",
    ),
    FixtureCase(
        "s-2",
        None,
        "CRITICAL",
        ("Account:elec.bill@paytm",),
        "Electricity connection will be disconnected at 9.30 pm tonight due to the unpaid "
        "bill. Call the officer immediately.",
    ),
    FixtureCase(
        "s-3",
        None,
        "MEDIUM",
        ("Domain:loan-instant-aprv.top",),
        "Instant loan approved without documents. Download the app and pay the processing "
        "charge to receive the amount.",
    ),
]

BENIGN_TEXT = (
    "Dear candidate, your Naukri profile matches our opening. Interview on Monday at our "
    "office. There is no fee at any stage of our hiring process. Regards, HR"
)
BENIGN = [
    FixtureCase("b-1", None, "LOW", (), BENIGN_TEXT),
    FixtureCase("b-2", None, "LOW", (), BENIGN_TEXT),
    FixtureCase(
        "b-3",
        None,
        "LOW",
        (TECHNOVA_PHONE,),
        "Is this number genuine? It says it is TechNova HR. " + BENIGN_TEXT,
    ),
]

ALL_CASES = [*TECHNOVA, *BITPROFIT, *KYC, *TASK_A, *TASK_B, *SINGLETONS, *BENIGN]
