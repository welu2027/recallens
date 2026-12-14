# Does Recallens know when it can't tell?

Coverage: share of recalled products it answers for correctly. Precision: share of its answers that are right (false alarms and wrong recalls count against it). Each row only answers at or above the threshold.

## Label photos (50 recalled, 40 ordinary, pooled over runs)

| Threshold | Coverage | Precision | Answers | Correct | False alarms |
|---|---|---|---|---|---|
| 0.00 | 52% | 81% | 32 | 26 | 1 |
| 0.50 | 52% | 81% | 32 | 26 | 1 |
| 0.60 | 52% | 81% | 32 | 26 | 1 |
| 0.70 | 34% | 85% | 20 | 17 | 1 |
| 0.80 | 32% | 89% | 18 | 16 | 1 |
| 0.85 | 32% | 94% | 17 | 16 | 0 |
| 0.90 | 32% | 94% | 17 | 16 | 0 |
| 0.95 | 32% | 94% | 17 | 16 | 0 |
| 1.00 | 32% | 94% | 17 | 16 | 0 |

## No-label photos (63 recalled, 87 ordinary, pooled over runs)

| Threshold | Coverage | Precision | Answers | Correct | False alarms |
|---|---|---|---|---|---|
| 0.00 | 35% | 81% | 27 | 22 | 0 |
| 0.50 | 35% | 81% | 27 | 22 | 0 |
| 0.60 | 35% | 81% | 27 | 22 | 0 |
| 0.70 | 35% | 81% | 27 | 22 | 0 |
| 0.80 | 32% | 80% | 25 | 20 | 0 |
| 0.85 | 29% | 82% | 22 | 18 | 0 |
| 0.90 | 19% | 86% | 14 | 12 | 0 |
| 0.95 | 8% | 100% | 5 | 5 | 0 |
| 1.00 | 0% | 100% | 0 | 0 | 0 |
