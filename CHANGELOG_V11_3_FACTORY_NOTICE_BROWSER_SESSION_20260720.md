# V11.3 Factory Notice Browser Session Edition - 2026-07-20

## 目的
解決 V11/V11.2 直接 HTTP 查詢 Domino SearchView 時收到 AUTH_REQUIRED 的問題。

## 修正方式
- 新增 PPIP 專用 Edge Persistent Profile。
- 使用者第一次由 GUI 開啟專用 Edge，手動登入公司 Web Notes。
- PPIP 不接收、不儲存帳號密碼。
- 產報時透過 Playwright + system Microsoft Edge，使用該專用 Profile 的 Session 查詢 FN。
- 最新 FN 仍由 SearchView XML 的 Created Date 最大值決定。
- FN 查詢失敗仍不阻斷主報表。

## 資安注意
專用 Browser Profile 可能保存 Session Cookie/Token，屬敏感登入狀態資料；只保存在使用者本機 LOCALAPPDATA，不得上傳 GitHub、不得分享。

## 主要異動
- 新增 integrations/factory_notice_browser.py
- 更新 integrations/factory_notice_connector.py
- 更新 app.py
- 更新 main.py
- requirements.txt 新增 playwright
- PPIP_Reporter.spec 收集 playwright
- build.yml 增加 browser integration import check
- 新增 tests/test_factory_notice_browser.py
