# PPIP V11.9.5 — 2026-12-04
- Backlog and Finished readers use populated headers and sparse row discovery instead of scanning worksheet dimensions.
- Unheaded trailing columns are intentionally excluded; named columns and internal gaps are retained. Rows containing only unheaded trailing values are excluded.
- Preserve green and strikethrough rules; remove 100-blank-model early stop.
- Log raw/effective range, candidate rows, progress and elapsed scan time.
- GitHub runs all pytest tests; existing Python 3.12 Windows build retained.
- FN connector, browser, report writer and loading calculations unchanged.
- Uses openpyxl normal-mode worksheet private `_cells` mapping; regression tests guard behavior. Invalid date-formatted IDs still produce openpyxl warnings; no guessed recovery of original values.
