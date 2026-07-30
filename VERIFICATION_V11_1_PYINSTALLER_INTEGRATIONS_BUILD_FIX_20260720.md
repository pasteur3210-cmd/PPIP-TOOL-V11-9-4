# Verification - V11.1 PyInstaller Integrations Build Fix

Date: 2026-07-20

## Verification objectives
Confirm that the V11 Factory Notice integration package is importable before build and included in the final one-file EXE.

## Build-time checks
1. `python -m compileall .`
2. Import check:
   `from integrations.factory_notice_connector import enrich_rows_with_latest_fn, DEFAULT_FN_SEARCH_ENDPOINT`
3. Factory Notice unit test:
   `python -m pytest tests/test_factory_notice_integration.py -q`
4. PyInstaller build using `PPIP_Reporter.spec`.
5. Post-build archive inspection using `pyi-archive_viewer`.

## Acceptance criteria
- Source import check: PASS
- Factory Notice unit tests: PASS
- PyInstaller build: PASS
- EXE archive contains `integrations.factory_notice_connector`: PASS
- No change to V11 FN business logic.
- No change to existing PPIP production calculations.

## Regression risk control
The modification is restricted to build configuration and CI verification. Application business modules are unchanged from V11.

## Expected runtime result
The EXE must no longer stop at startup with:

`ModuleNotFoundError: No module named 'integrations'`
