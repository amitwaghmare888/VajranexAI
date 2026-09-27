# Report notes

Material for the project report, collected as each part is built.

## Stage transition prior (P0)
`backend/app/stages/config.yaml` holds P0, the prior for next-stage prediction. Each row gives the likely next stages after the current one, and every row sums to 1.

The values are hand-set by the team from public descriptions of Indian cyber-fraud typologies. They are starting points, to be compared with a learned matrix P1 in Sprint 5; they are not measured frequencies. Typologies used:
- Task and job scams (MHA I4C and CERT-In advisories, 2023 to 2025).
- KYC-update SMS phishing.
- Courier and customs "digital arrest" calls.
- SIM-swap account takeover.

| From | Main transitions | Reasoning |
|---|---|---|
| S1 Initial contact | S2 0.45, S3 0.20 | A first message usually builds trust or pushes a link next. |
| S2 Social engineering | S7 0.40, S3 0.25 | Job and task scams ask for a registration or task fee right after the move to WhatsApp or Telegram. Other schemes send a link. |
| S3 Phishing delivery | S4 0.55 | A phishing link exists to collect credentials. |
| S4 Credential harvest | S6 0.55, S7 0.30 | Stolen OTPs and passwords are used to take over accounts or to authorise payments. |
| S5 Impersonation | S7 0.45, S4 0.30 | Posing as a bank, police or customs officer leads to a "fine" or "verification" payment, or to OTP requests. |
| S6 Account takeover | S8 0.60 | Money is moved out of a taken-over account at once. |
| S7 Financial exploitation | S8 0.70, S2 0.15 | Paid money is layered through mule accounts. Victims are often pushed for "one more fee". |
| S8 Money movement | S7 0.50, S2 0.30 | Repeat extraction, or a follow-up "recovery" scam. |

Graph-feature boosts (for example, a payment identifier multiplies S7 by 1.5) are listed with their reasons in the same file. Every prediction shows the prior and the boosts that produced it.
