# PPIP V10.1 - Long Idle Blank Current FCD As-of Date Fallback

Date: 2026-07-20

## Purpose
修正「超過6個月沒生產的機種」分析：當 First Sheet 中某個 Region + Model Name 沒有任何有效 Current FCD 時，原 V10 會直接略過，造成已存在 Backlog 但尚未排定 FCD 的長期未生產機種無法列入。

## New Rule
1. 若同一 Region + Model Name 至少有一筆有效 Current FCD：維持 V10 邏輯，取最早有效 Current FCD 作為下次出貨日期。
2. 若同一 Region + Model Name 完全沒有有效 Current FCD：以報表 As-of Date 作為「判定基準日期」。
3. 當 As-of Date > Previous Actual Date + 6 calendar months 時，列入「超過6個月沒生產的機種」。
4. 此時「下次出貨日期」顯示「未排日期」，並增加「判定基準日期」及「判定方式」。
5. 若同一 Model 同時存在有效 Current FCD 與空白 Current FCD，優先採用有效 Current FCD，不使用 As-of Date fallback。

## Modified Files
- core/long_idle_analyzer.py
- core/validator.py
- main.py
- tests/test_long_idle_analysis.py
- README_GITHUB_BUILD.md
- VERIFICATION_LONG_IDLE_6MONTH_20260717.md

## Compatibility
- 不修改原 Loading、Risk、Blank FCD Loading、Shipped、Excluded 流程。
- 不修改 GitHub Actions、PyInstaller spec、Streamlit UI 啟動方式。
