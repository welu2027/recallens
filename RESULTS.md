# Results log

Held-out test set: `data/test_split.json` (frozen; tuning recalls excluded). Each row is one evaluation; ranges are over repeated runs of the same photos.

| Date | Code | Model | Rulebook | Caught (held-out) | False alarms | Runs |
|---|---|---|---|---|---|---|
| 2026-12-14 | `9e2547a` | claude-sonnet-5-5 | 3376 recalls | 26/50 | 1/40 | 1 |

## No-label matching (photo of the whole product)

Held-out set: `data/nolabel_split.json` (the query photo is hidden from the index). Negatives: ordinary products from Wikimedia Commons.

| Date | Code | Model | Image model | Caught | Right recall shortlisted | Wrong recall flagged | False alarms | Runs |
|---|---|---|---|---|---|---|---|---|
| 2026-12-14 | `9e2547a` | claude-sonnet-5-5 | nomic-embed-vision-v1.5-Q | 22/63 | 27/63 | 5/63 | 0/87 | 1 |
| 2026-12-22 | `a2e3dd6` | claude-sonnet-5-5 | nomic-embed-vision-v1.5-Q | 28/100 | 50/100 | 8/100 | 0/87 | 1 |
