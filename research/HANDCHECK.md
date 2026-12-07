# How to do the hand-check (about 1 hour)

The identifiability numbers come from an AI reading each recall notice. A blind human check is what
makes them believable.

1. `python scripts/make_handcheck.py` (already done if `research/handcheck.csv` exists). It picks a
   random sample, 12 per category, and hides the AI's answers.
2. Open `research/handcheck.csv` in Google Sheets or Excel. For each row, open the notice link and read
   how a consumer is told to identify an affected product. Fill in:
   - **your_checkability**: exactly one of
     - `label`: someone holding only the product can tell, from codes printed on it (model, serial, date code)
     - `label_plus_website`: printed codes plus a lookup on the company's website
     - `needs_packaging_or_receipt`: needs the box, packaging, receipt or purchase records
     - `by_appearance`: every unit is recalled (or the whole product type is banned), so recognizing it is enough
     - `unclear`: the notice doesn't say how to tell
   - **models_correct**: `Y` if the model numbers in `ai_models_found` match the notice exactly (or both are empty), else `N`
   - **notes**: anything odd
3. Save as CSV in the same place, then run `python scripts/score_handcheck.py`. It writes
   `research/handcheck_results.md` with the agreement rate, Cohen's kappa and every disagreement.

Decide each row from the notice alone; don't look at the AI's answers until you've finished.
