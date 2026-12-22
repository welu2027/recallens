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

## No-label photos (100 recalled, 87 ordinary, pooled over runs)

| Threshold | Coverage | Precision | Answers | Correct | False alarms |
|---|---|---|---|---|---|
| 0.00 | 28% | 78% | 36 | 28 | 0 |
| 0.50 | 28% | 78% | 36 | 28 | 0 |
| 0.60 | 28% | 78% | 36 | 28 | 0 |
| 0.70 | 28% | 78% | 36 | 28 | 0 |
| 0.80 | 22% | 79% | 28 | 22 | 0 |
| 0.85 | 18% | 82% | 22 | 18 | 0 |
| 0.90 | 13% | 87% | 15 | 13 | 0 |
| 0.95 | 5% | 100% | 5 | 5 | 0 |
| 1.00 | 0% | 100% | 0 | 0 | 0 |
