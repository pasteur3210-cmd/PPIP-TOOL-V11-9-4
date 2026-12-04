# V11.9.6 — Windows log handle fix
- Base: V11.9.5. Close and detach PPIP log handlers after report success or failure, and before reconfiguring logging.
- Move smoke test execution from module import to a pytest test function; preserve direct script invocation.
- Add regression tests for success, failure, reconfiguration, file deletion and ZIP integrity.
- No changes to Backlog, Long Idle, Loading, FN, GUI or build workflow.
