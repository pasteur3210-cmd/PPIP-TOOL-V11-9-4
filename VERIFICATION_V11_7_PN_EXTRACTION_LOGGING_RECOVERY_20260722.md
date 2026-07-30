# V11.7 Verification
Date: 2026-07-22

## PN extraction tests
- With space: `VR-3033u-CTU-P1 (732128-004)` -> `732128-004`
- Without space: `GRG-4362-CTN-P1(738124-006)` -> `738124-006`
- Explicit PN column has priority over model_raw fallback.
- Normalized backlog propagates PN and pn_source.

## Runtime checks
- PN_EXTRACTION_DONE records pattern/extracted/missing counts.
- PN_EXTRACTED_FROM_MODEL_RAW records successful fallback extraction.
- PN_VALIDATION records model_raw pattern count versus extracted count.
- Test Log fails if model_raw contains PN but extraction is missing.
- Test Log fails if FN update is enabled but Date_Loading Unique PN is zero.

## Logging checks
- Runtime / Debug / Error / Data Quality / Test / Run Summary are persisted under LocalAppData.
- A complete execution-log ZIP is generated beside the output report for UI download.
- Validation Log is included in the execution-log ZIP.

## Corporate-network acceptance
Final FN retrieval must still be verified on Comtrend intranet with dedicated Edge logged in and kept open.
