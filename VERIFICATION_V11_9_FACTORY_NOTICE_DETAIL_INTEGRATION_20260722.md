# V11.9 Verification
Date: 2026-07-22

## Unit checks
- Two Order Numbers are paired with two Quantities.
- Reasons/notes section is extracted between section boundaries.
- Unchecked change items are excluded.
- Checked ECR/ECO item is retained.
- Empty Procedure Change remains blank.
- Checked Material Change Timing is retained; unchecked items are excluded.
- SearchView UNID is converted to OpenDocument URL.

## Runtime checks
Expected log events:
- FN_DETAIL_FETCH_START
- FN_DETAIL_FETCH_DONE
- FN_DETAIL_CACHE_HIT (when applicable)
- FN_DETAIL_PARSED
- FN_DETAIL_PARSE_ERROR (only on failures)

## Excel acceptance
Factory_Notice_Latest must contain the new detail columns without changing PN row cardinality.
Date_Loading row count and Loading total must remain unchanged.

## Corporate intranet limitation
Actual OpenDocument HTML structure may vary across historical FN templates. Final acceptance requires running V11.9 against real Comtrend FN documents and reviewing Debug/Test logs.
