# Worn-label stress test

The 50 held-out label photos, checked as photographed and with three kinds of damage: blur (Gaussian, radius about 0.6% of the photo's longest side), a soft glare spot covering roughly a sixth of the photo, and a quarter of the resolution. Damage is seeded, so reruns damage each photo the same way.

| Photo | Caught (right recall) | Flagged a different recall | No match, asked to retake the photo | No match, no retake prompt | Errors |
|---|---|---|---|---|---|
| As photographed | 25/50 (50%) | 5/50 | 16/50 | 4/50 | 0 |
| Blurred | 10/50 (20%) | 2/50 | 35/50 | 3/50 | 0 |
| Glare spot | 24/50 (48%) | 5/50 | 18/50 | 3/50 | 0 |
| Low resolution | 17/50 (34%) | 3/50 | 28/50 | 2/50 | 0 |

What to look for: when damage makes a label unreadable, the safe outcome is "No match, asked to retake the photo", not a different recall. This run uses the same AI model and rulebook as the app.
