# V11.3 Verification - Factory Notice Browser Session

## 靜態驗證
- Python syntax/compile check: PASS
- Factory Notice XML latest-date parser regression: PASS
- Dedicated local profile path test: PASS
- integrations import check: PASS

## 尚需公司內網實機驗證
由於開發環境無法連線公司 intranet2.comtrend.com，也沒有使用者 Domino Session，因此下列項目必須在公司內網 EXE 實測：
1. 專用 Edge 首次人工登入可成功保存 Session。
2. 關閉專用 Edge 後，勾選『更新最新 Factory Notice』可取得 SearchView XML。
3. PN 732128-004 應取得最新 FN（依實際當下資料為準）。
4. Profile 被占用時應回報 PROFILE_IN_USE，而主報表仍可產出。

## 回歸要求
FN 模組不得改變 Loading、Risk、Blank FCD、6-month analysis 的既有計算。
