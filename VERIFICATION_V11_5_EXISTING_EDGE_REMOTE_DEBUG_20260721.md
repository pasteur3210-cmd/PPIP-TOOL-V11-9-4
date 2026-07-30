# V11.5 Verification
Date: 2026-07-21

## Static/Unit Verification
- Dedicated Edge uses remote debugging on 127.0.0.1:9223.
- No `--no-sandbox` flag.
- Session checker uses `connect_over_cdp`.
- No `launch_persistent_context` remains in FN browser integration.
- Missing running Edge returns BROWSER_NOT_RUNNING immediately.
- Login HTML is classified AUTH_REQUIRED.
- Domino XML is classified LOGIN_OK.
- Browser is never closed by PPIP after CDP attachment.
- Main PPIP report remains isolated from FN query failure.

## Security
- No automatic credential entry.
- No stored username/password in source or GitHub.
- Cookie/token values are not logged.
- Remote debugging binds to localhost only.
- Dedicated browser profile remains local user data and is excluded from Git.

## Environment Limitation
Actual LOGIN_OK -> PN SearchView -> Latest FN requires validation inside the Comtrend corporate network with the real Domino session.
