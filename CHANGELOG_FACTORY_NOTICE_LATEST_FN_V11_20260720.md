# PPIP V11 Factory Notice Latest FN Integration - Change Log

Date: 2026-07-20

## Goal
Add an optional Factory Notice lookup to PPIP. For each PN in the production report, query the internal Domino SearchView endpoint and keep only the FN number with the newest Created Date.

## Security design
- No automatic login.
- No username/password is stored in source code, GitHub, logs, or output files.
- No cookies or tokens are logged.
- If Domino rejects the request because an authenticated session is required, the FN status becomes `AUTH_REQUIRED` and the production report still completes.

## Added
- `integrations/factory_notice_connector.py`
- Optional UI checkbox: `更新最新 Factory Notice`
- PN extraction from explicit PN column or Model text such as `GRG-4362-CTN-P1 (738124-006)`.
- Domino SearchView query using `db=/web/FN.nsf`, `vw=vByNo`, `query=<PN>`.
- XML parser selects `MAX(Created Date)`; web UI sort order does not affect the result.
- New report sheet: `Factory_Notice_Latest`.
- Back log rows receive `pn`, `latest_fn`, `latest_fn_date`, `fn_query_status`.
- Runtime/debug/test/validation records for FN integration.

## Backward compatibility
FN integration is disabled by default. Existing Loading, Risk, Blank FCD, shipped/excluded, factory mapping and >6 month logic are unchanged.
