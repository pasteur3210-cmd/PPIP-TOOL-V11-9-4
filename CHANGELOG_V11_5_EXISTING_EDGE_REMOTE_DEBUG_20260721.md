# V11.5 Existing Edge Session / Remote Debugging Edition
Date: 2026-07-21

## Root Cause
V11.4 used normal Edge for manual login, then launched a second Playwright headless persistent context for session checking. The two browser executions were not the same live session and could fail in PyInstaller/Profile scenarios with BROWSER_ERROR.

## Changes
- Manual login Edge launches non-blocking with localhost remote debugging port 9223.
- Session check attaches to the same running Edge with Playwright `connect_over_cdp`.
- FN queries use the same running authenticated Edge session.
- User must keep the dedicated FN Edge open while checking session and generating the report.
- Removed the old persistent-context relaunch pattern.
- UI displays the real session-check error message.
- Default production-run logs are stored under `%LOCALAPPDATA%\PPIP_Reporter\logs`.
- FN failure remains non-blocking for the PPIP main report.
- Account/password/Cookie/Token values are never written to logs.

## Expected Flow
1. Open dedicated FN Edge.
2. Login manually to Web Notes.
3. Keep Edge open.
4. Click session check.
5. Confirm LOGIN_OK.
6. Enable Factory Notice update and generate report.
7. Close Edge after report generation.

## GitHub files changed
- app.py
- main.py
- integrations/factory_notice_browser.py
- tests/test_factory_notice_browser.py
- README_GITHUB_BUILD.md
- CHANGELOG_V11_5_EXISTING_EDGE_REMOTE_DEBUG_20260721.md
- VERIFICATION_V11_5_EXISTING_EDGE_REMOTE_DEBUG_20260721.md
