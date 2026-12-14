# What's new here, and what isn't (checked Dec 7, 2026)

Claim only what's actually new. Prior work and existing tools, with sources:

## Already exists: don't claim these as firsts
- **Recall-alert and recall-search apps.** CPSC's own Recall App (2019) lets people search by product name
  or model ([CPSC](https://cpsc.gov/Newsroom/News-Releases/2019/CPSC-Releases-New-Recall-App)). Commercial apps
  match recalls to products you own and send alerts (RecallDefense, RecallSentry, Recall Alert & Safety News, on the
  App Store); most rely on barcodes.
- **Photographing a label to add a product to a watch list.** Recalled.co describes snapping a photo of a
  label or model number to identify a product and monitor it
  ([Product Hunt](https://www.producthunt.com/posts/1238434)). So "photo of the label" alone isn't new.
- **Recalled children's products for sale secondhand.** Kirschman & Smith found recalled children's products
  on eBay ([Injury Prevention, 2007](https://injuryprevention.bmj.com/content/13/4/228)); CHOICE (Australia, 2020)
  and Consumer Reports (eBay, Facebook Marketplace, Craigslist, Mercari) found banned or recalled baby products on
  every platform they checked ([Consumer Reports](https://www.consumerreports.org/babies-kids/how-to-avoid-unsafe-used-baby-gear-when-shopping-online-a7805010094/)).
- **What notices must contain.** For mandatory recalls, federal rules already require notices to identify the
  exact locations of product tags and labels and what's printed on them, plus photographs
  ([16 CFR 1115.27](https://www.law.cornell.edu/cfr/text/16/1115.27)). Most recalls are voluntary.
- **Name clash.** A WordPress plugin called "RecallLens" offers CPSC recall search. Consider this before
  publishing widely under the name "Recallens".

## What appears to be new (no prior example found; phrase as "we found no prior...")
1. **Measuring identifiability across all recalls:** the share of every CPSC recall (2016–2026) that a person
   can check from the product itself vs. only with the box or receipt, with a blind human validation, and the
   trend over time.
2. **No-label matching evaluated on held-out photos:** retrieving a recall from a different photo of the product
   than the one indexed, with a false-alarm test on ordinary products of the same kinds.
3. **Calibrated abstention for a safety tool:** reporting how precision changes as the tool answers less often,
   rather than a single accuracy number.
4. **An open, machine-checkable recall dataset:** per-recall affected models, serial/date rules and checkability,
   refreshed daily.
5. **Checkability of secondhand listings:** how often a listing even shows enough to check it.

Re-search before the final paper; this field moves fast.
