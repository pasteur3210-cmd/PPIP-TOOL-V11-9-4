# V11.9.2 PN-centric Factory_Notice_Latest
Date: 2026-07-22

## Changes
- Factory_Notice_Latest column order: PN, Model Name, Latest FN, ...
- One PN produces exactly one row.
- Model Name is taken from the current production-report PN->Model mapping, not from all Model Names listed inside an FN.
- Multiple Latest FN values remain in the same PN row.
- Multiple work orders and quantities remain in the same row and same fields.
- FN detail parsing cannot create additional PN rows.
- PN-to-multiple-Model conflicts are recorded in Runtime/Debug logs.
- Dashboard Factory Notice Found counts FOUND and MULTIPLE_LATEST.
- Existing Runtime, Debug, Error, Test, Validation and Execution Log ZIP remain enabled.
