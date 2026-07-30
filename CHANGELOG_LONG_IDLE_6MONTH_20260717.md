# PPIP V10 - 超過6個月沒生產機種分析
日期：2026-07-17

## 修改目的
新增「超過6個月沒生產的機種」工作表。以每個來源 Excel 的 Finished 2025 / Finished 2026 中 Actual date 作為歷史出貨日期，以最左邊第一個 Sheet 的 Current FCD 作為下一次出貨日期。

## Model 比對規則
此功能專用 Model Name Key：
- 移除尾端括號料號，例如 `(738124-006)`
- 移除尾端 `-P<number>` 版本，例如 `-P1`, `-P2`
- 例：`GRG-4362-CTN-P1 (738124-006)` -> `GRG-4362-CTN`
- 其他有意義後綴（例如 CTN/ALE/DIG）不自動移除
- 比對單位：Region + Model Name

## 日期規則
- Previous Shipment = Finished 2025 / 2026 中相同 Region + Model Name 的最大 Actual date
- Next Shipment = 最左邊第一個 Sheet 中相同 Region + Model Name 的最小有效 Current FCD
- 超過6個月 = Next FCD > Previous Actual Date + 6 calendar months
- 恰好6個月不列入

## 架構隔離
Finished Sheet 由 `core/long_idle_analyzer.py` 獨立讀取，不加入原本 `read_backlog_zip()` 的 Loading/Risk/Backlog 主資料，因此不影響既有 Loading 總數。

## 新增輸出
- Excel Sheet：`超過6個月沒生產的機種`
- `logs/debug/debug_{run_id}.log`
- `logs/test/test_log_{run_id}.log`

## 新增/修改檔案
- 新增 `core/long_idle_analyzer.py`
- 修改 `main.py`
- 修改 `reports/dvt_report_writer.py`
- 修改 `core/validator.py`
- 修改 `utils/logger.py`
- 修改 `app.py`

## 驗證重點
1. Finished Sheet 大小寫不敏感（含 ROW 的 `finished 2026/2025`）。
2. 歷史取最新 Actual date。
3. 下一次取最早有效 Current FCD。
4. 只列 Next FCD > Previous Actual + 6 calendar months。
5. Finished 歷史資料不進入既有 Loading。
6. Runtime/Error/Data Quality/Debug/Test/Validation/Run Summary 均保留同一 run_id。
