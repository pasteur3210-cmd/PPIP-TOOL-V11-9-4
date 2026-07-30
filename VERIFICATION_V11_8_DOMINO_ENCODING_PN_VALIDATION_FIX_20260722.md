# V11.8 Verification
Date: 2026-07-22

## Unit verification
- UTF-8 XML decoding.
- HTTP charset priority.
- XML declaration encoding detection.
- CP950 fallback decoding.
- Big5 XML decoding.
- Shared PN_PATTERN validation.
- Existing PN/FN/browser regression tests.

## Runtime verification
Expected logs:
- FN_SESSION_PREFLIGHT = LOGIN_OK
- FN_BATCH_QUERY_START with non-zero unique PN
- FN_RESPONSE_DECODE for each successful HTTP response
- FN_QUERY_DONE with FOUND / NOT_FOUND / MULTIPLE_LATEST
- No UnicodeDecodeError should be classified as BROWSER_ERROR.

## PN validation
`PN_EXTRACTION_DONE` and `PN_VALIDATION` must use the same PN pattern and report consistent counts.

## Operational acceptance
Keep the dedicated FN Edge open during Session Check and report generation. Closing it correctly produces BROWSER_NOT_RUNNING.

## Environment limitation
Final live Domino encoding/FN retrieval requires validation on the Comtrend corporate intranet.
