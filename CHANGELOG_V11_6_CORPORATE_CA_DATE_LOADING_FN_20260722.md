# V11.6 Corporate CA Fix + Date_Loading Latest FN Integration
Date: 2026-07-22

## Root causes addressed
1. Playwright APIRequestContext could not verify the corporate intranet certificate chain.
2. Previous FN enrichment queried all backlog PN values instead of only the PN values used by Date_Loading.
3. Latest FN information was not placed directly in Date_Loading.
4. Playwright exception call logs could expose authentication Cookie/LtpaToken values.

## Changes
- Create one FN-only Playwright APIRequestContext from the authenticated Edge storage state.
- `ignore_https_errors=True` is allowed only after validating the endpoint host is exactly `intranet2.comtrend.com`.
- Reuse one CDP/Edge/API request context for all unique Date_Loading PN queries in a run.
- Date_Loading now includes PN as a grouping key.
- Query only unique PN values present in Date_Loading.
- Add `Latest FN`, `Latest FN Date`, and `FN Query Status` to Date_Loading.
- Keep Factory_Notice_Latest as one-row-per-PN audit sheet.
- Preserve Date_Loading row count and Loading total during FN LEFT-JOIN enrichment.
- Redact Cookie, LtpaToken, Authorization, and Bearer token values from surfaced/logged exception text.
- Support `MULTIPLE_LATEST` when exact same latest Domino CreatedDate has multiple FN numbers.
- Runtime/test/debug logs remain under `%LOCALAPPDATA%\PPIP_Reporter\logs`.

## Non-regression
Monthly_Loading and Weekly_Loading grouping layouts are unchanged.
FN integration does not change Loading quantities.
