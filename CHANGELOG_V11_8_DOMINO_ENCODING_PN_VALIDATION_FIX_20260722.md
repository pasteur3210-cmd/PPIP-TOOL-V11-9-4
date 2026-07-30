# V11.8 Domino Encoding Fix + PN Validation Repair
Date: 2026-07-22

## Root Cause 1 - Domino response decoding
The authenticated Edge session and FN batch query were working, but Playwright `APIResponse.text()` decoded the Domino SearchView response as UTF-8. Some real corporate Domino responses contain CP950/Big5 encoded bytes, causing UnicodeDecodeError and incorrectly reporting BROWSER_ERROR.

## Fix
- Replace `response.text()` with `response.body()` raw bytes.
- Add `decode_domino_response()`.
- Decode priority:
  1. HTTP Content-Type charset
  2. XML declaration encoding
  3. UTF-8-SIG
  4. UTF-8
  5. CP950
  6. Big5
- Encoding failures are classified as `ENCODING_ERROR`.
- Runtime/Debug logs record encoding used, encoding source, and response byte count.
- Authentication Cookie/LtpaToken values remain redacted.

## Root Cause 2 - PN validation mismatch
V11.7 normalizer correctly extracted PN values, but `main.py` used a separately escaped regular expression and reported 0 PN-pattern rows.

## Fix
- `main.py` now imports and reuses `core.normalizer.PN_PATTERN`.
- PN extraction and PN validation use one shared pattern.
- Add query-completeness test.

## Operational rule
The dedicated Factory Notice Edge must remain open until report generation finishes.
