# V11.2 GitHub Pytest Fix - 2026-07-20

## 問題
GitHub Actions 執行 `python -m pytest tests/test_factory_notice_integration.py -q` 時，
因建置環境未安裝 pytest，發生 `No module named pytest` 並以 exit code 1 中止。

## 修正
在 `.github/workflows/build.yml` 的 Install dependencies 步驟新增：
`python -m pip install pytest`

## 影響範圍
僅修改 GitHub Actions 測試/建置環境。
未修改 PPIP 主程式、Factory Notice 查詢邏輯、報表計算邏輯與 PyInstaller spec。

## GitHub 更新
必須覆蓋：
- `.github/workflows/build.yml`

建議新增：
- `CHANGELOG_V11_2_GITHUB_PYTEST_FIX_20260720.md`
