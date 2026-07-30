# V11.9.3 Verification
Date: 2026-07-30

## Automated tests
- Finished 2023–2026 support.
- Case/space/underscore/hyphen sheet-name variants.
- Missing 2023/2024 sheets are non-blocking.
- Cross-year MAX Actual date selection.
- Actual date can differ from the Finished sheet-name year.
- Existing six-calendar-month, model-normalization, FN, PN, browser, detail and Loading regression tests.

## Acceptance criteria
- 2023/2024 history can add previously missing long-idle models.
- Loading totals and Factory Notice results remain unchanged.
- Only `超過6個月沒生產的機種` and its diagnostics are affected.
