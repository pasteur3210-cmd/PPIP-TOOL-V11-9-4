# V11.9 Factory Notice Detail Integration
Date: 2026-07-22

## New Factory_Notice_Latest columns
- 工單單號
- 生產數量
- 變更原因及注意事項
- 變更事項
- 作業方式變更
- 用料變更導入時間
- FN Detail Status

## Architecture
PN -> SearchView -> Latest FN -> ViewEntry UNID -> OpenDocument -> Detail HTML Parser.

## Detail rules
- Multiple work orders remain in one PN/FN summary row, separated by line breaks.
- `變更事項` records checked checkbox options only.
- `用料變更導入時間` records checked options only, plus directly related PAK/Part Location text.
- `作業方式變更` remains blank when the section has no content.
- Multiple Latest FN documents remain in one PN row and each detail block is prefixed with its FN number.
- Detail documents are cached by URL during one report run to avoid duplicate downloads.

## Logging
Adds FN_DETAIL_FETCH_START / DONE / CACHE_HIT / PARSE_ERROR and parsed-field debug records.
Credentials, Cookie, LtpaToken and Authorization remain redacted.

## Non-regression
FN detail integration does not change Date_Loading row count or Loading quantity.
