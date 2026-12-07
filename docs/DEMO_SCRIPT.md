# VAJRANEX AI: 10-minute demo script

The live demo for the final review, in order. Every case, message and identifier is synthetic.
The backup video (`docs/demo/vajranex-demo.mp4`, about 2 minutes as `vajranex-demo-short.mp4`)
walks the same steps; play it if the laptop fails.

## Before the review (15 minutes ahead)

1. Laptop on mains power. Close the IDE, Notion, Docker Desktop and other heavy apps (the demo needs about 1.5 GB free).
2. Wi-Fi off. The demo runs fully offline: threat-intel fixtures, rules decision backend, LLM off.
3. `just demo`: rebuilds the separate demo database (`backend/var/demo/`, never the dev database), investigates the 11 demo cases (about 30 seconds) and starts the app. Wait for `demo: ready at http://localhost:5173`.
4. In a second terminal: `just demo-check`. Every line must say PASS. If anything fails, run `just demo` again.
5. Browser: Edge, zoom 100 percent, dark theme, one tab at http://localhost:5173/sign-in, system notifications off.
6. Sign in as the demo investigator (`DEMO_USER_EMAIL`, default `investigator@vajranex.example`; the password is `DEMO_USER_PASSWORD` in `.env`). The admin and a read-only viewer exist too (`DEMO_ADMIN_*`, `DEMO_VIEWER_*`).
7. Keep this file and the SBI SMS below open in a text editor for copy and paste.

SBI SMS for step 4 (from `backend/tests/golden/phishing_link_case/message.txt`):

```
Dear SBI customer, your YONO account will be blocked today because your KYC is pending.
Turant apna KYC update karo: http://sbi-kyc-update.in/login
Verify your PAN card details here also: http://testsafebrowsing.appspot.com/s/phishing.html
Share the OTP you receive to complete verification. Helpline: +91 90000 12345
- SBI KYC Team
```

Hindi SMS for step 3 (evaluation message `s-ele-05`):

```
बिजली विभाग: आपका कनेक्शन आज बंद होगा। बकाया 1,250 रुपये इस UPI पर तुरंत भेजें: bijli.dept@ybl
```

## What the demo database holds

| Case | Created | Risk | Why it is there |
|---|---|---|---|
| TechNova data entry offer (Hinglish) | 20 days ago | Critical | first TechNova victim |
| SBI YONO KYC SMS with lookalike link | 18 days ago | Critical | pre-investigated copy of step 4 |
| CBI digital arrest call (Hindi) | 16 days ago | High | mule UPI on the watchlist (read notification) |
| TechNova joining fee | 14 days ago | Critical | WhatsApp chat export, second victim |
| YouTube likes task scam (Telegram) | 11 days ago | Medium | task scam |
| Crypto trading returns | 9 days ago | High | chat export |
| Infoplus interview invite | 7 days ago | Low | genuine |
| Instant loan processing fee | 6 days ago | High | loan domain on the watchlist (unread notification) |
| Electricity disconnection SMS | 4 days ago | High | remote-access app request |
| TechNova security deposit | 3 days ago | High | third victim; matches the TechNova phone added to the watchlist 10 days ago (unread notification) |
| HDFC debit alert | 1 day ago | Low | genuine |

The three TechNova cases share a phone, a UPI ID and a domain: they form one campaign.

## The demo

Each step: what to click, what to say (one or two lines), the slide it supports, and the fallback.

### 1. Sign-in (0:00, 40 s)

- **Click**: nothing at first; let the globe turn for a few seconds. Then type the investigator email and password, **Sign in**.
- **Say**: "VAJRANEX links evidence from many victims into one knowledge graph; the globe shows evidence traces resolving into identifiers. Accounts are per workspace, with admin, investigator and viewer roles."
- **Slide**: Introduction and problem statement.
- **Fallback**: if the globe does not animate, sign in and move on; it is decoration. If sign-in fails, check `.env` passwords and run `just demo` again (it recreates the accounts).

### 2. Dashboard (0:40, 60 s)

- **Click**: **Dashboard**. Point at the KPI cards and their sparklines, cases per stage, the most reused identifiers (the TechNova phone and UPI ID), recent cases. Switch the range to 7 days and back to 30.
- **Say**: "Three weeks of cases. The dashboard shows open and high-risk cases, confirmed claims and cross-case links; the TechNova phone number already appears in three cases."
- **Slide**: System overview and modules.
- **Fallback**: if a card shows an error, press Retry; if the dashboard is empty, the demo database is wrong: stop and run `just demo`.

### 3. Quick Check on a Hindi message (1:40, 70 s)

- **Click**: **Quick Check**, paste the Hindi SMS above, **Check**. Show the verdict, the reasons (Why), the likely next stage and the advice.
- **Say**: "Quick Check is the early-warning mode: one message, no case, an answer in about a second, in English, Hinglish or Hindi. Nothing is stored."
- **Slide**: Early detection (Quick Check) and multilingual support.
- **Fallback**: use the built-in sample buttons on the Quick Check page; if Quick Check fails, open the case "CBI digital arrest call (Hindi)" to show a Hindi message analysed.

### 4. The SBI case, live (2:50, 2 min)

- **Click**: **Cases**, **New case**. Title "SBI YONO KYC SMS (live)", paste the SBI SMS, **Run investigation**. Narrate the pipeline steps as they complete. Then show the overview: risk, current stage, predicted next stage.
- **Say**: "Each evidence item is hashed, then specialist agents run: text, URL and identifiers. Entities go into the knowledge graph, claims are corroborated across independent sources, and the case gets a fraud stage and the two most likely next stages." When the watchlist step fires: "the lookalike domain is on the watchlist, so the case is flagged and everyone is notified."
- **Slide**: Golden pipeline (architecture) and fraud stage prediction.
- **Fallback**: if the run fails or hangs past 30 seconds, open the pre-investigated case **SBI YONO KYC SMS with lookalike link** (same message) and continue from its overview.

### 5. Claims and the evidence chain (4:50, 75 s)

- **Click**: **Claims** tab. Open a confirmed claim: show its status, confidence and the corroboration chain (tool, artifact, excerpt). Point at the SHA-256 of the evidence. Then the **Evidence** tab: the same SHA-256 on the evidence item.
- **Say**: "Every claim cites artifacts in the provenance store, and every artifact carries the SHA-256 of the evidence it came from. A claim is CONFIRMED only when independent source families agree; the LLM never confirms anything on its own."
- **Slide**: Corroboration and chain of custody.
- **Fallback**: use the pre-investigated SBI case; any of its claims shows the chain.

### 6. TechNova graph and campaign (6:05, 90 s)

- **Click**: **Cases**, open **TechNova security deposit**, **Graph** tab. Search `98` in the node search and press Enter: the phone's inspector says it appears in 3 cases. Then **Campaigns**: open the TechNova Solutions Pvt Ltd campaign (3 cases, shared phone, UPI ID and domain, active span).
- **Say**: "Three victims, three separate complaints, one operation. Entity resolution links the same phone, UPI ID and domain across cases, and the campaign view groups them."
- **Slide**: Knowledge graph and cross-case campaign detection.
- **Fallback**: if the graph canvas is slow, switch the graph to **List**; or go straight to **Campaigns**.

### 7. Watchlist and the bell (7:35, 45 s)

- **Click**: **Watchlist**: entries with notes, match counts and recent matches. Then the bell in the top bar: the unread watchlist matches (TechNova phone, loan domain, and the SBI domain from step 4).
- **Say**: "Investigators mark identifiers as malicious. Any new case containing one is flagged and everyone in the workspace is notified; the TechNova number was added after the second case and caught the third."
- **Slide**: Watchlist alerts.
- **Fallback**: if the bell shows nothing new, open **TechNova security deposit**, **Claims**: the watchlist claim is there.

### 8. The genuine interview stays Low (8:20, 30 s)

- **Click**: **Cases**, open **Infoplus interview invite**.
- **Say**: "A genuine interview invite with no fee stays Low. The system is built to avoid false alarms on real recruiters and bank alerts too (HDFC debit alert, Low)."
- **Slide**: Results: false positives.
- **Fallback**: open **HDFC debit alert** instead.

### 9. Evaluation results (8:50, 40 s)

- **Click**: **Settings**, **Evaluation**. Scroll through the headline table (ablation and baselines), risk distribution, stage and next-stage scores.
- **Say**: "Evaluated offline on a held-out test split of hand-labelled English, Hinglish and Hindi messages, with an ablation of each component. Numbers are in docs/EVALUATION.md."
- **Slide**: Evaluation and ablation.
- **Fallback**: open `docs/EVALUATION.md` or the charts in `backend/eval/results/charts/`.

### 10. The printed report (9:30, 30 s)

- **Click**: open the SBI case, **Report** tab, **Download PDF**, then print or save as PDF.
- **Say**: "The explainable report: risk, narrative, lifecycle, every claim with its evidence chain and full SHA-256, recommended actions (call 1930) and limitations, ready to attach to a complaint."
- **Slide**: Explainable report and conclusion.
- **Fallback**: open `/cases/<id>/report/print` directly, or show a PDF saved during the rehearsal.

## If everything fails

Play `docs/demo/vajranex-demo.mp4` (full walk) or `docs/demo/vajranex-demo-short.mp4` (2 minutes) and narrate over it. Record them with `just demo-video` while `just demo` is running (needs ffmpeg). Each recording adds a live SBI case; afterwards stop the demo (Ctrl+C) and start it again with `just demo` for a fresh database (`just demo-reset` rebuilds it without starting the app; the app must be stopped first because Windows keeps the open database file locked).
