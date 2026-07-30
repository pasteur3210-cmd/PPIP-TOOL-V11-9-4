# PPIP V10 驗證紀錄 - 超過6個月沒生產機種

## 測試輸入
- Forecast(order) backlog--NA-20260717.zip
- 模式：First Sheet only
- 排除綠色已出貨列：Yes

## 回歸驗證（V9 原輸出 vs V10 測試輸出）
既有 KPI 完全一致：
- Raw Rows: 140 -> 140
- Main Report Rows: 122 -> 122
- Shipped Green Rows: 15 -> 15
- Model Strikethrough Excluded Rows: 3 -> 3
- Raw Shipment Qty: 401,869 -> 401,869
- Main Report Qty: 387,656 -> 387,656
- Shipped Green Qty: 12,203 -> 12,203
- Model Strikethrough Excluded Qty: 2,010 -> 2,010
- Scheduled Qty (Dated FCD): 372,376 -> 372,376
- Blank Current FCD Loading Qty: 15,280 -> 15,280
- Total Loading Qty incl Blank FCD: 387,656 -> 387,656
- Risk Rows: 18 -> 18

結論：新增 Finished 歷史分析未改變原 Loading / Risk / Blank FCD / Shipped / Excluded 結果。

## 新功能實測
- Finished sheets found: 8（4個Region x Finished 2025/2026，含 ROW 小寫 finished）
- History valid Actual-date rows: 413
- Future valid Current-FCD rows: 126
- Matched Region + Model Name keys: 18
- >6 months flagged models: 5

## 實測列出機種
- EU-Czech / VG-8027u-KRL
- EU-Czech / VR-3033u-CTU
- EU-Spain / Housing Top+Front Panel
- NA / NexusLink 3122-CTU
- NA / VR-3033u-CTU

## Log / Validation
本次成功產出：
- Runtime Log
- Error Log
- Data Quality Log
- Debug Record
- Test Log
- Run Summary
- Validation Log

## 驗證結果
PASS

## V10.1 Addendum - 2026-07-20
新增 Blank Current FCD fallback 驗證：
- 無有效 Current FCD 的 Model，使用報表 As-of Date 作為判定基準。
- 有有效 Current FCD 時不使用 fallback。
- `下次出貨日期=未排日期` 的列，其 `判定方式` 必須為 `Current FCD空白，依報表日期判定`。
- 原有 Loading Validation 繼續執行，確保新增功能不影響既有 Loading totals。
