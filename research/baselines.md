# Recallens vs. simpler methods

Same held-out photos for every method. Label methods all use the AI's saved reading of each photo, so the only difference is how that reading is matched to recalls. A catch means the right recall is the answer; a false alarm means an ordinary product was flagged as recalled.

Matching is re-run on the current rulebook (3404 recalls), which has grown since the photos were read, so the full Recallens row can differ by one or two from the original run in RESULTS.md.

## Label photos (50 recalled, 40 ordinary)

| Method | Caught | False alarms |
|---|---|---|
| Exact code lookup (type the model number into a recall search) | 16/50 (32%) | 0/40 |
| Brand + product keyword search, top result | 14/50 (28%) | 36/40 |
| Recallens, codes only (no brand/product fallback) | 17/50 (34%) | 2/40 |
| Recallens (full) | 26/50 (52%) | 2/40 |

## Photos of the whole product, no label (100 recalled, 87 ordinary)

| Method | Caught | False alarms |
|---|---|---|
| Image search alone (closest-looking recall photo is the answer) | 34/100 (34%) | 87/87 (it always returns a closest photo) |
| Recallens (image search shortlist of 6, then the AI compares) | 28/100 (28%) | 0/87 |

Image search alone always names *some* recall, so every ordinary product would be flagged. The AI comparison step is what lets Recallens say "no match".
