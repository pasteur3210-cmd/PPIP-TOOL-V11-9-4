# V11.6 Verification
Date: 2026-07-22

## Verification scope
- Python syntax compilation.
- Corporate FN endpoint host restriction.
- Sensitive authentication text redaction.
- Date_Loading FN enrichment preserves row count.
- Date_Loading FN enrichment preserves Loading total.
- Latest FN selection remains based on MAX Domino CreatedDate, independent of web UI sort.
- FN query failures remain non-blocking for the main PPIP report.

## Required corporate-network acceptance test
1. Open the dedicated FN Edge.
2. Login to Web Notes and keep Edge open.
3. Verify PPIP session check returns LOGIN_OK.
4. Generate report with FN update enabled.
5. Verify Date_Loading contains PN / Latest FN / Latest FN Date / FN Query Status.
6. Verify Factory_Notice_Latest contains one row per queried PN.
7. Compare Date_Loading Loading totals before/after FN enrichment; they must be identical.
8. Confirm `%LOCALAPPDATA%\PPIP_Reporter\logs` contains runtime/debug/test records.
9. Search all logs for `LtpaToken=` and raw `cookie:` values; no authentication value may be exposed.

## Environment limitation
The Comtrend intranet and real Domino authentication cannot be reached from the development environment, so final corporate CA + live FN retrieval must be verified on the user's company network.
