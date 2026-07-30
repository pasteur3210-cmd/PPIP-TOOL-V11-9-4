# PPIP V11 Factory Notice Latest FN Integration - Verification

Date: 2026-07-20

## Verified logic
1. PN extraction: `GRG-4362-CTN-P1 (738124-006)` -> `738124-006`.
2. Search result parsing uses Domino `viewentry` XML.
3. FN number is read from column 0.
4. Created Date is read from column 5.
5. Latest FN is selected by maximum Created Date, not by the current screen order.
6. Multiple FN results for one PN produce one `Latest FN` row.
7. `AUTH_REQUIRED`, `CONNECTION_FAILED`, HTTP errors, invalid XML and no-match cases do not stop PPIP report generation.
8. Existing production calculations are isolated from the FN integration.

## Known limitation
A normal Python HTTP request does not automatically inherit an already logged-in Chrome/Edge Domino browser session. If the SearchView endpoint requires that browser session, V11 will return `AUTH_REQUIRED`. This is intentionally non-blocking and avoids storing credentials. A later secure session-sharing method can be added after confirming the company authentication policy.
