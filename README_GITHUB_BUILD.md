# GitHub Actions 組譯說明

## 上傳到 GitHub 的內容

請將本資料夾內所有檔案與資料夾上傳到 GitHub Repository 根目錄。

必要檔案：
- app.py
- main.py
- streamlit_launcher.py
- requirements.txt
- PPIP_Reporter.spec
- PPIP_Reporter_CLI.spec
- .github/workflows/build.yml
- collectors/
- core/
- reports/
- utils/
- config/
- logs/
- outputs/
- validation/
- tests/

## GitHub 編譯方式

1. 進入 GitHub Repository
2. 點選 Actions
3. 選擇 Build PPIP Reporter EXE
4. 點選 Run workflow
5. 編譯完成後下載 Artifacts：PPIP_Production_Planning_Reporter_EXE

## 產出檔案

- PPIP_Production_Planning_Reporter.exe  
  Streamlit Web UI 啟動版。執行後會開啟本機 Web UI。

- PPIP_Reporter_CLI.exe  
  CLI 命令列版本。

## CLI 使用範例

```bat
PPIP_Reporter_CLI.exe Production_Schedule.zip --as-of-date 2026-06-24 --output-dir outputs --log-dir logs --validation-dir validation
```

## 注意事項

Streamlit 打包成 EXE 時第一次啟動會較慢，且仍會以瀏覽器方式開啟 UI。
如果要改成真正 Windows GUI，需要另外改寫成 Tkinter / CustomTkinter 版本。

## V9 Build Note
本版已移除 CLI 編譯步驟。GitHub Actions Artifact 只會包含：
- PPIP_Production_Planning_Reporter.exe
- README.md
- README_GITHUB_BUILD.md

## V10 (2026-07-17) 新功能：超過6個月沒生產的機種
報表新增 `超過6個月沒生產的機種` Sheet：
- Finished 2025/2026：取相同 Region + Model Name 最新 Actual date
- 最左邊 First Sheet：取相同 Region + Model Name 最早有效 Current FCD
- Model Name 例：`GRG-4362-CTN-P1 (738124-006)` -> `GRG-4362-CTN`
- 判定：Next Current FCD > Previous Actual Date + 6 calendar months
- 新增 Debug Record 與 Test Log 下載

## V10.1 (2026-07-20) Blank Current FCD fallback
- `超過6個月沒生產的機種`：若某 Region + Model Name 沒有任何有效 Current FCD，改用報表 As-of Date 與 Finished Actual date 比較。
- 超過 6 個 calendar months 時仍列入清單。
- `下次出貨日期` 顯示 `未排日期`。
- 新增 `判定基準日期` 與 `判定方式` 欄位。
- 若同 Model 同時有有效 Current FCD 與空白 Current FCD，優先使用有效 Current FCD。

## V11 - Factory Notice Latest FN
- UI can optionally enable `更新最新 Factory Notice`.
- The program queries the Domino SearchView endpoint by PN and selects the FN with the newest Created Date.
- No automatic login and no credentials are stored.
- If authentication is required, the report still completes and `FN Query Status` shows `AUTH_REQUIRED`.

## V11.1 PyInstaller integrations build fix (2026-07-20)
V11.1 explicitly packages the `integrations` local package used by Factory Notice lookup. GitHub Actions now verifies the module before build, runs the FN unit tests, and inspects the built EXE archive after PyInstaller packaging. This prevents a build from being published when `integrations.factory_notice_connector` is missing from the frozen executable.


## V11.3 Factory Notice Browser Session
1. 第一次執行 EXE 後，在 UI 按「開啟/登入 Factory Notice 專用 Edge」。
2. 在該專用 Edge 中手動登入公司 Web Notes；確認 FN 頁面可使用後關閉專用 Edge。
3. 回到 PPIP，勾選「更新最新 Factory Notice」後產報。
4. 專用 Profile 位於 `%LOCALAPPDATA%\PPIP_Reporter\fn_browser_profile`，可能含 Session Cookie/Token，請勿上傳 GitHub 或分享。
5. GitHub runner 不需執行 `playwright install`，V11.3 使用目標 Windows 電腦已安裝的 Microsoft Edge (`channel=msedge`)。

## V11.4 Factory Notice Browser Non-Blocking Fix

First-time FN setup:
1. Click `開啟/登入 Factory Notice 專用 Edge`.
2. PPIP returns immediately; complete Web Notes login in the dedicated Edge window.
3. Close the dedicated Edge window.
4. Click `檢查 Factory Notice 登入狀態`.
5. When status is `LOGIN_OK`, enable `更新最新 Factory Notice` and generate the report.

The dedicated profile is local only and must not be uploaded to GitHub:
`%LOCALAPPDATA%\\PPIP_Reporter\\fn_browser_profile`


## V11.5 Factory Notice 使用方式
1. 按「開啟/登入 Factory Notice 專用 Edge」。
2. 在該 Edge 人工登入 Web Notes。
3. **保持專用 Edge 開啟，不要關閉。**
4. 回 PPIP 按「檢查 Factory Notice 登入狀態」。
5. 顯示 `LOGIN_OK` 後，勾選「更新最新 Factory Notice」。
6. 產生報表。
7. 報表完成後再關閉專用 Edge。

V11.5 使用 localhost Remote Debugging (`127.0.0.1:9223`) 連接同一個 Edge Session，不保存帳號密碼。


## V11.6 Factory Notice / Date_Loading
- FN 查詢來源改為 `Date_Loading` 的 Unique PN。
- `Date_Loading` 新增：`PN`、`Latest FN`、`Latest FN Date`、`FN Query Status`。
- 公司內網憑證處理由 FN 專用 Request Context 處理，且 HTTPS bypass 僅允許 `intranet2.comtrend.com`。
- 專用 Edge 必須保持開啟直到報表完成。
- 登入資訊、Cookie、LtpaToken 不會寫入 Log。


## V11.7 PN Extraction / Logs
- PN 優先讀取原始 PN 欄位；若空白，從 `model_raw` 內的 `(xxxxxx-xxx)` 擷取。
- Back log 明細會增加 `pn_source`，便於追蹤 PN 來源。
- 產報完成後提供 `PPIP_Execution_Logs_<run_id>.zip`，內含 Runtime / Debug / Error / Data Quality / Test / Run Summary / Validation。


## V11.8 Domino Encoding
- SearchView 回應改用 raw bytes 解碼，不再直接使用 `response.text()`。
- 支援 HTTP charset、XML encoding、UTF-8、CP950、Big5。
- FN 專用 Edge 必須保持開啟直到產報完成。
- PN Validation 與 PN Extraction 共用 `core.normalizer.PN_PATTERN`。


## V11.9 Factory Notice Detail
`Factory_Notice_Latest` 新增工單單號、生產數量、變更原因及注意事項、變更事項、作業方式變更、用料變更導入時間。
詳細內容從 Latest FN 的 OpenDocument HTML 擷取；勾選欄位只保留 checked 項目。


## V11.9.1
Factory_Notice_Latest 新增 Model Name，並強化 Lotus Domino 表單值解析與 Detail Parser 精度。


## V11.9.3 – 長期未生產歷史範圍
`超過6個月沒生產的機種` 現在讀取所有存在的 `Finished 2023`、`Finished 2024`、`Finished 2025`、`Finished 2026`。
缺少某年度 Sheet 不會中止報表；程式會記錄 Warning，並使用其他存在年度的有效 `Actual date`。
