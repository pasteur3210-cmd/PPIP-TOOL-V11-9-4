# Verification — 2026-12-04
Python 3.13.5 Linux: compileall PASS; pytest 49 PASS (47 existing + 2 sparse-range tests).
Actual 20261204 ZIP: report generated in 30.08 seconds; 236 raw rows, 58 green, 6 strike, 172 report rows, loading/monthly/weekly 602190; 14 history sheets, 843 valid actual dates, 82 invalid, 11 flagged; quantity validation PASS.
Actual 20260724 ZIP: report generated in 19.29 seconds; loading/monthly/weekly 389540; quantity validation PASS.
Both runs without FN and without user factory mapping. Existing FN tests passed; live corporate FN not verified. No identical-environment old/new timing comparison or full baseline report equivalence claim. Windows EXE, Python 3.11/3.12 runtime and Ruff not executed locally (unavailable). Existing openpyxl date warnings remain. GitHub workflow retains Python 3.12 and runs full tests before EXE build.
