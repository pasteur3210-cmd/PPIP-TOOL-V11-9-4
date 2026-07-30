# V11.4 Verification - Factory Notice Browser Non-Blocking Fix

Date: 2026-07-21

## Verification Scope
- Python syntax/import integrity
- Non-blocking login browser launch behavior
- No `--no-sandbox` argument in the login browser command
- Session response classification
- Latest FN date selection regression
- Factory Notice integration regression tests

## Acceptance Criteria
1. Clicking the FN login button returns control to PPIP immediately after launching Edge.
2. Closing Edge is not required for the Streamlit callback to return.
3. `--no-sandbox` is not used in the manually launched Edge command.
4. Session check reports a finite status and has a hard timeout.
5. A failed FN session does not stop the main PPIP report.
6. Existing Latest FN XML parser still chooses the maximum Created Date.

## Known Environment Limitation
The actual Comtrend intranet/Domino authentication cannot be reached from the development environment. Final end-to-end validation of `LOGIN_OK -> PN query -> Latest FN` must be performed inside the company network on the target Windows PC.
