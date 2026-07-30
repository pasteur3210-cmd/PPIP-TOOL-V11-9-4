# V11.6.1 GitHub Test Compatibility Fix
Date: 2026-07-22

## Root Cause
V11.6 changed malformed XML status from `INVALID_XML` to `PARSE_ERROR`, while the existing regression test `tests/test_factory_notice_integration.py` still required `INVALID_XML` or `NOT_FOUND`. GitHub Actions therefore stopped with exit code 1 before PyInstaller build.

## Fix
- Restore malformed XML status to `INVALID_XML` for backward compatibility.
- Update GitHub workflow to run legacy FN tests plus new V11.6 tests.
- Node.js 20 deprecation annotation is a warning only and is not the build failure cause.

## Files changed
- `integrations/factory_notice_connector.py`
- `.github/workflows/build.yml`
- `CHANGELOG_V11_6_1_GITHUB_TEST_COMPATIBILITY_FIX_20260722.md`
