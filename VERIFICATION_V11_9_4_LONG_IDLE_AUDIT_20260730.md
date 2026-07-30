# V11.9.4 查核與驗證報告

## 自動測試
pytest -q：47 passed

## 核心查核
- Finished 2023~2026 全部掃描。
- 日期以 Actual date 儲存格為準，不以 Sheet 名稱年份推算。
- 最新歷史日期使用 MAX Actual date。
- 下次生產日期使用 MIN Current FCD；全空白時使用報表基準日。
- 超過6個月規則：comparison_date > add_months(last_actual, 6)。
- 配對優先：PN + Model 精確候選集合；無候選才使用唯一系列回退。
- 系列多候選不自動配對，輸出 REVIEW。
- 無歷史資料輸出 NO_HISTORY，不再靜默略過。

## VG-8032 驗證
- Current Model：VG-8032u-DIG (301135-009)
- Model Family：VG-8032U
- 配對方式：PN＋Model精確比對
- 最新 Actual date：2025-08-25
- Current FCD：2026-09-24
- 6個月門檻：2026-02-25
- 間隔：395天 / 12個月30天
- 結果：>6個月

## 其他需人工確認
- GRG-4372u-DIG (301154-001)：NO_HISTORY
- STB-7078-DIG (301153-001)：NO_HISTORY
