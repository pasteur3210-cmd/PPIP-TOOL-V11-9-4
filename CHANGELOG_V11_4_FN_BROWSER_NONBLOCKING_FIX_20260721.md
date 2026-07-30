# V11.4 Factory Notice Browser Non-Blocking Fix

Date: 2026-07-21

## Root Cause
V11.3 used Playwright `launch_persistent_context()` for the manual login workflow and waited until the browser context closed. In the actual Windows/Edge environment, closing the visible Edge window did not always terminate/release the context immediately, causing the Streamlit callback to remain blocked and PPIP to appear frozen.

## Changes
1. Manual FN login now launches Microsoft Edge with `subprocess.Popen()` and returns immediately.
2. Removed the login workflow dependency on Playwright persistent-context waiting.
3. The login command deliberately does not use `--no-sandbox`.
4. Added an independent `Factory Notice Session` check button.
5. Added status handling: `LOGIN_OK`, `AUTH_REQUIRED`, `PROFILE_IN_USE`, `SESSION_CHECK_TIMEOUT`, `SERVER_UNAVAILABLE`, `UNEXPECTED_RESPONSE`.
6. Added a session preflight in `main.py`. If the session is unavailable, PPIP skips all PN queries and still completes the normal production report.
7. Added hard request timeouts for session checks and individual PN queries.
8. Added runtime/debug events for browser launch and session preflight.
9. The Factory Notice checkbox is enabled only after a successful `LOGIN_OK` check in the Streamlit UI.

## Security
- No username/password is stored by PPIP.
- Cookie/token values are not written to runtime/debug logs.
- The dedicated Edge profile remains under the local user profile and must not be committed to GitHub.

## Backward Compatibility
No changes were made to Loading, Risk, Blank FCD, Factory Mapping, Long Idle (>6 months), Shipped, or Excluded calculations.
