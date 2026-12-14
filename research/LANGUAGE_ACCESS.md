# Do recall notices reach families who don't read English?

**Why it matters.** CPSC's own language access plan notes that Spanish is the most common non-English
language spoken at home in the U.S., with about 42 million speakers, and that Spanish speakers make up the
largest share of people with limited English proficiency
([CPSC Language Access Plan, Dec 2024](https://cpsc.gov/s3fs-public/CPSC_Language_Access_Program_December_2024.pdf)).

**What CPSC commits to.**
- Spanish translations of recall notices are made "subject to funding availability"; the plan gives no
  coverage target, counts or timeline (same source).
- Beyond Spanish, recall-related translations are mostly aimed at businesses (Chinese versions of the recalls
  page for foreign stakeholders; regulations in Chinese, Indonesian, Korean, Spanish and Vietnamese)
  ([CPSC documents in other languages](https://cpsc.gov/Business--Manufacturing/International/Summary-of-Documents-in-Foreign-Languages)).
- In 2023 and 2024 a CPSC commissioner pushed for companies doing voluntary recalls to provide recall messaging
  in Spanish and other common languages
  ([Arnold & Porter summary, Jan 2024](https://www.arnoldporter.com/en/perspectives/blogs/consumer-products-and-retail-navigator/2024/01/cpsc-recall-communications-spanish-language-update)).

**What we measure.** `scripts/language_access_audit.py` (run in the Evaluate workflow) checks every recall
since 2016 for a Spanish version and writes `research/language_access_data.md`. Recallens' own answer: the
interface in 13 languages and recall details translated on demand, with the English notice linked as the
official version.
