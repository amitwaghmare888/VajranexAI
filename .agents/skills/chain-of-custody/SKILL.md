---
name: chain-of-custody
description: Use when implementing evidence integrity, audit trail, sealed evidence export, or the complaint-ready export pack in VAJRANEX.
---

# Chain of Custody and Export Packs

## Integrity
- SHA-256 on raw bytes at ingest (already required). Add a `Verify integrity` action that re-hashes stored files and shows pass/fail per item.
- Every access, export and change to evidence is written to the audit log.
- Derived evidence (OCR text, transcripts, parsed messages) keeps `parent_evidence_id` and the tool_run that produced it.

## Sealed evidence bundle (export)
Zip containing: original files, `manifest.json` (case id, evidence ids, filenames, hashes, sizes, ingest time, uploader), `claims.json`, `report.pdf`, and `manifest.sha256` (hash of the manifest). Verification script `tools/verify_bundle.py` recomputes everything.

## Complaint-ready pack (India)
A one-click export that helps a victim or investigator file with the National Cyber Crime Reporting Portal (cybercrime.gov.in) or call the 1930 helpline:
- Incident summary in plain English (and Hindi if selected), timeline of events, list of identifiers involved (phone numbers, UPI IDs, account numbers, URLs, amounts, dates), list of evidence files with hashes.
- It is a prepared document only. VAJRANEX never submits anything to any portal automatically.
- Include a notice: "Report financial fraud to 1930 as early as possible."
Verify portal and helpline details on the official site before the final demo.

## Privacy
Export dialog lets the user redact identifiers of the victim (masking with the same pii_mask rules) for sharing outside law enforcement.
