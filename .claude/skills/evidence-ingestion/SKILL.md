---
name: evidence-ingestion
description: Use when adding or changing how evidence enters VAJRANEX: uploads, WhatsApp chat exports, screenshots (OCR), PDFs, URL lists, audio, telecom simulation, or bulk demo case import. Do not use for analysis logic.
---

# Evidence Ingestion

## Supported inputs
- Pasted text / SMS
- WhatsApp chat export (.txt, Android and iOS formats): `tools/whatsapp_parser.py` splits into Message evidence items with sender, timestamp, text. Timestamps drive the case timeline and stage ordering.
- Screenshots (png/jpg): local OCR with Tesseract (`eng+hin`) or RapidOCR; OCR text becomes a text evidence item linked to the image evidence (DERIVED_FROM).
- PDF: pdfplumber text + metadata + links; scanned PDFs fall back to OCR.
- URL list: one evidence item per canonical URL (deduplicated).
- Audio (wav/mp3/ogg/m4a/opus from WhatsApp voice notes): ffmpeg to 16k mono wav; optional local faster-whisper (small, CPU, int8) transcript as derived text evidence.
- Telecom simulation: button in UI generates labeled simulated events.
- Case bundle import (zip with manifest.json) for synthetic and golden cases.

## Rules
1. Hash raw bytes (SHA-256) before any conversion; derived items store `parent_evidence_id`.
2. Reject files over 20 MB and unknown MIME types with a clear API error.
3. Deduplicate by hash within a case.
4. Store files under `data/uploads/<case_id>/<sha256>.<ext>`.
5. Ingestion never calls external APIs; it only stores, converts and derives.
