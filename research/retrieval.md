# Image search: how deep does the shortlist need to be?

100 held-out product photos (each photo's own copy hidden from the index; 0 couldn't be downloaded). Image model: `nomic-ai/nomic-embed-vision-v1.5-Q`. The app currently shows the AI a shortlist of 6.

| Shortlist size | Right recall in the shortlist |
|---|---|
| 1 | 34/100 (34%) |
| 3 | 43/100 (43%) |
| 6 | 50/100 (50%) |
| 12 | 59/100 (59%) |
| 24 | 63/100 (63%) |
| 50 | 66/100 (66%) |

A bigger shortlist gives the AI more chances to find the right recall, but costs more per check (each candidate is one more photo for the AI to compare).
