# V11.9.3 – Long Idle History 2023–2026
Date: 2026-07-30

## Scope
The `超過6個月沒生產的機種` analysis now scans all available Finished history sheets for 2023, 2024, 2025 and 2026.

## Rules
- Accepts case-insensitive sheet names and optional spaces, `_`, or `-`.
- Missing Finished years are non-blocking and written to Runtime/Debug logs.
- Columns continue to be identified by header name, not fixed column index.
- The last production date is MAX(valid Actual date) across all available 2023–2026 sheets.
- The Finished sheet-name year is never used as the production date.
- Invalid/blank Actual date rows are skipped and counted.
- Exact six calendar months remains excluded; only greater than six months is flagged.
- The long-idle analyzer remains isolated from Loading/FN calculations.

## Logging
Adds:
- LONG_IDLE_HISTORY_SCAN_START
- LONG_IDLE_FINISHED_SHEET_FOUND
- LONG_IDLE_FINISHED_SHEET_MISSING
- LONG_IDLE_MODEL_LAST_ACTUAL_SELECTED
- LONG_IDLE_HISTORY_SCAN_DONE

Existing Runtime, Debug, Error, Data Quality, Test, Validation and Execution Log ZIP mechanisms remain enabled.
