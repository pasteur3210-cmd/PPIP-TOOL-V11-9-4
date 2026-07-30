# V11.9.4 Long Idle Audit 修改報告

## 基礎版本
PPIP_GitHub_Build_Ready_V11.9.3_LongIdle_2023_2026_20260730

## 問題
V11.9.3 僅以 Region + normalize model 交集進行比對。未配對的 Backlog 機種不會出現在報表，也沒有原因欄位可追查；PN 不同、尾碼不同或系列名稱差異時可能造成漏判或誤判。

## 修改
1. 新增 PN 擷取與 PN 精確比對。
2. 保留 Model 精確比對，並合併同一 normalize model 的所有歷史日期後取 MAX Actual date。
3. 新增唯一 Model Family 回退比對；系列候選超過一種時標記 REVIEW，不自動配對。
4. 新增 Long_Idle_Audit 分頁，列出所有 Backlog 機種的 MATCHED / NO_HISTORY / REVIEW 狀態及原因。
5. 「超過6個月沒生產的機種」新增 PN、Model Family、配對方式、配對 Key、前次歷史機種欄位。
6. Run Summary 與 Test Log 新增 Audit 統計。

## 實檔驗證
EU-Spain 2026-07-24 Backlog：
- Audit 機種數：6
- 超過6個月：3
- NO_HISTORY：2
- REVIEW：0
- VG-8032u-DIG (301135-009)：成功列出，前次 Actual date 2025-08-25，下次 FCD 2026-09-24，395 天。
