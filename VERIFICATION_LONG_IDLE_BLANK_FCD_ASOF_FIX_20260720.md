# PPIP V10.1 Verification - Blank Current FCD As-of Date Fallback

Date: 2026-07-20

## Test Input
- Forecast(order) backlog--NA-20260717.zip
- As-of Date: 2026-07-20

## Verification Result
- Python unit tests: 3 PASS
- Full report generation: PASS
- Existing Loading Validation: PASS
- Raw/Main Loading Qty: 387,656
- Monthly Loading Qty: 387,656
- Blank Current FCD Loading Qty: 15,280
- Long-idle flagged models: 6
- Long-idle rows flagged through Blank Current FCD As-of fallback: 1

## Confirmed Fallback Example
- Region: NA
- Model Name: MDU-4640md-ATL
- Current Model: MDU-4640md-ATL-P1 (756105-001)
- Previous Actual Date: 2025-06-09
- Current FCD: blank -> report displays `未排日期`
- Comparison Date: 2026-07-20 (As-of Date)
- 6-month threshold: 2025-12-09
- Gap: 406 days / 13個月11天
- Result: >6個月, correctly included

## Regression Check
The long-idle analyzer remains isolated from the main loading pipeline. Existing Monthly/Weekly/Date Loading calculations continue to include blank Current FCD under `未排日期`, and the validation quantity remains PASS.
