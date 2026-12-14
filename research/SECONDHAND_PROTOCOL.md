# Secondhand-market audit: protocol

**Question.** In public secondhand listings for children's products, (1) how often does the listing show
enough to check for a recall (a readable model number, or clear photos of the product), and (2) how many
listings look like recalled products?

**Prior work (cite it).** Kirschman & Smith (Injury Prevention, 2007) found recalled children's products on
eBay; CHOICE (Australia, 2020) and Consumer Reports found banned or recalled baby products on major
marketplaces. What's new here: measuring *checkability* of listings and screening them automatically.

**Collect (by hand, about 2 hours for 100 listings)**
1. Platforms: eBay, Mercari, Craigslist (your area), Facebook Marketplace (only if logged in normally; never scrape).
2. Search terms (rotate): high chair, baby lounger, infant swing, bassinet, crib bumper, baby walker,
   dresser (kids), bunk bed, toddler tower, play yard, baby bath seat, kids helmet.
3. For each listing, take a screenshot of the photos and the title/description. Save as
   `research/listings/<id>_1.png`, `<id>_2.png`...
4. Add a row to `research/listings.csv`:
   `listing_id, platform, search_term, date_seen, title, description, photo_files`
   (`photo_files` separated by `;`). **Never record seller names, usernames, locations or prices beyond the item.**
5. Don't contact sellers or buy anything. This is observation only.

**Run**
`python scripts/audit_listings.py` → `research/secondhand_results.csv` and `research/secondhand_summary.md`.

**Verify (required).** Open every "Possible match" or "Recalled" result and compare it with the official
notice yourself. Fill in `verified` (Y/N/unsure). Only verified matches are reported as recalled products.

**Report.** Share of listings with a readable model number; share with photos clear enough to compare;
verified matches (count and product types). Never publish listing links or seller details.

**Ethics.** It's illegal to sell recalled products in the U.S. (CPSA §19). If you verify a match, you can
report it on SaferProducts.gov or to the platform; don't confront sellers.
