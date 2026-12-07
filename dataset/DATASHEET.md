# Recall Rulebook: datasheet

**What it is.** One row per U.S. Consumer Product Safety Commission (CPSC) recall since 2016, turned into
rules a program can check: the affected model numbers and UPCs, which serial numbers or date codes are
covered, where the codes are printed, and whether a person holding only the product can tell if theirs is
affected ("checkability").

**Why it exists.** Recall notices are written for people, not programs, so tools can't easily answer
"is the one in my hand affected?". It was built for Recallens, a photo-based recall checker, and for a study
of how many recalls can be checked from the product itself.

**Files**
- `recall_rulebook.csv`: one row per recall (flattened)
- `recall_rulebook.jsonl`: full rules per recall, including each affected version's serial/date rules

**How it was made**
1. Recall notices downloaded from the CPSC Recalls API (public data).
2. Each notice read by an AI model (Anthropic Claude) with a fixed prompt
   (`recallens/rules.py`) that copies model numbers exactly and never invents them.
3. A blind human hand-check of a stratified random sample measures agreement
   (`research/handcheck_results.md`).

**Fields that matter**
- `checkability`: `label` (printed codes identify affected units), `label_plus_website` (printed codes plus
  the company's lookup), `needs_packaging_or_receipt`, `by_appearance` (every unit recalled, so recognizing
  the product is enough), `unclear`.
- `partial_recall`: true when only some serial numbers or date codes are affected.

**Limits**
- Labels come from an AI; see the hand-check for measured accuracy. Errors are most likely between
  `label` and `label_plus_website`, and for notices with long model tables.
- Notices that were updated after download aren't reflected until the next refresh.
- This is a research and screening resource, not an official determination. Always confirm with the official notice.

**License.** CPSC recall data is a U.S. government work (public domain). The extracted rules and labels are
released under CC BY 4.0. Please cite: Lu, W. (2026). *Recall Rulebook*. https://github.com/welu2027/recallens

**Maintenance.** Refreshed daily by a GitHub Action in the Recallens repository.
