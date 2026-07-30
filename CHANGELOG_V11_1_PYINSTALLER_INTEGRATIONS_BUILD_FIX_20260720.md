# PPIP V11.1 - PyInstaller Integrations Build Fix

Date: 2026-07-20

## Issue
The V11 EXE built successfully on GitHub Actions, but failed at runtime with:

`ModuleNotFoundError: No module named 'integrations'`

The GitHub repository already contained:

- `integrations/__init__.py`
- `integrations/factory_notice_connector.py`

Therefore the source layout was correct. The failure was in the PyInstaller packaging configuration.

## Root cause
V11 introduced a new top-level local Python package named `integrations`, but `PPIP_Reporter.spec` did not explicitly collect that package. The frozen EXE contained `main.py`, while the runtime import from `main.py` to `integrations.factory_notice_connector` could not be resolved.

## Fix
1. Added `integrations` to the PyInstaller `datas` list.
2. Added `collect_submodules('integrations')` to `hiddenimports`.
3. Added repository root to PyInstaller `pathex`.
4. Added a GitHub Actions pre-build import check.
5. Added Factory Notice unit tests before packaging.
6. Added a post-build PyInstaller archive inspection. The workflow now fails if `integrations.factory_notice_connector` is not present in the EXE archive.

## Functional impact
No Factory Notice query logic was changed.
No Loading, Risk, Blank FCD, Long Idle, Shipped, Excluded, or report calculation logic was changed.

## Files changed
- `PPIP_Reporter.spec`
- `.github/workflows/build.yml`

## Files added
- `CHANGELOG_V11_1_PYINSTALLER_INTEGRATIONS_BUILD_FIX_20260720.md`
- `VERIFICATION_V11_1_PYINSTALLER_INTEGRATIONS_BUILD_FIX_20260720.md`
