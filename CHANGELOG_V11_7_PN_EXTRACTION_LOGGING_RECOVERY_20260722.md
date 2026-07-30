# V11.7 PN Extraction + Logging Recovery Fix
Date: 2026-07-22

## Root Cause 1: FN query PN count was zero
The source backlog stores PN inside `model_raw`, for example:
- `VR-3033u-CTU-P1 (732128-004)`
- `GRG-4362-CTN-P1(738124-006)`

The normalizer only copied explicit PN columns and did not fall back to `model_raw`.
Therefore `pn` remained blank, Date_Loading Unique PN became 0, and no FN query was executed.

## Fix
PN resolution priority:
1. Valid explicit PN field.
2. PN pattern `xxxxxx-xxx` extracted from `model_raw`.
3. MISSING.

Adds `pn_source` = SOURCE_PN / MODEL_RAW / MISSING.

## Root Cause 2: Logging was difficult to retrieve
Runtime/debug/error/test logs were created under LocalAppData, while the user mainly received the Validation Excel.

## Fix
- Keep persistent logs under `%LOCALAPPDATA%\PPIP_Reporter\logs`.
- Add a downloadable `PPIP_Execution_Logs_<run_id>.zip` containing Runtime, Debug, Error, Data Quality, Test, Run Summary, and Validation Log.
- UI adds one-click `下載完整執行紀錄 ZIP`.

## Validation
- If `model_raw` contains a PN pattern but PN extraction fails, TEST_PN_01 fails.
- If FN update is enabled and Date_Loading Unique PN remains 0, TEST_PN_03 fails.
- Existing Loading row-count and quantity validations remain active.
