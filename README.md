# Recallens

Snap a photo and find out if a product has been recalled. Recallens reads the model, serial and date code on a label, or compares a photo of the whole product with recall photos, and checks it against U.S. CPSC recalls.

Answers: **Recalled**, **Possible match** (near match, a look-alike, or only some units are recalled), or **No match found**, which never means safe.

**Try it:** https://recallens-app.streamlit.app/ · **Usage:** https://recallens-app.streamlit.app/?stats=1

## What it does

- **Check a label:** an AI model reads the codes on the label; Recallens matches them against the Recall Rulebook, with the recall photo shown next to yours.
- **No label:** photograph the whole product, or upload a screenshot of a secondhand listing. An image model finds the recalls that look most alike, then the AI compares them side by side. It can only say "Possible match".
- **Search recalls:** by brand, product or model number, free, no photo.
- **My saved items:** saved products are rechecked against the newest recalls each time you open your bookmarked link. The list lives only in the link.
- **13 languages built in** (English, Spanish, Chinese, Tagalog, Vietnamese, Arabic, French, Korean, Russian, Haitian Creole, Portuguese, Hindi), plus any other language translated on the fly.
- **Telegram bot:** send a photo, get a verdict.
- **Stays current:** a daily GitHub Action downloads new CPSC recalls, builds their rules and photo index, and commits them; the app redeploys automatically.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # paste your Anthropic API key into .env (never commit it)
streamlit run app.py
```

## Data pipeline

```bash
python scripts/fetch_recalls.py --start 2016-01-01    # download recalls
python scripts/build_rulebook.py                      # turn every notice into checkable rules (8 at a time)
python scripts/build_photo_index.py                   # recall photos -> thumbnails + image embeddings
python scripts/translate_ui.py                        # interface translations (data/i18n/)
```

## Testing (results in [RESULTS.md](RESULTS.md))

Run everything on GitHub: **Actions → Evaluate → Run workflow** (needs the `ANTHROPIC_API_KEY` Actions secret).

- **Label test:** `data/test_split.json`, 50 CPSC label photos, frozen before any results and excluding the 10 tuning recalls. Ordinary labels from Wikimedia Commons are the false-alarm test.
- **No-label test:** `data/nolabel_split.json`, 100 recalls. Each query photo is hidden from the index, so Recallens has to find the recall from its *other* photos. Ordinary products of the same kinds are the false-alarm test.
- **Knows when it can't tell:** `research/calibration.md` shows precision vs. coverage as the confidence threshold rises.
- Each test runs 3 times and reports the range. `python -m pytest -q` runs the offline unit tests.

## Research

- `research/identifiability.md`: how many recalls can be checked from the product itself, by year, for all vs. children's products.
- `research/HANDCHECK.md`: a blind human check of the AI's labels (agreement, Cohen's kappa).
- `research/SECONDHAND_PROTOCOL.md`: screening hand-collected secondhand listings.
- `research/NOVELTY.md`, `research/LANGUAGE_ACCESS.md`: prior work and the language-access question, with sources.
- `dataset/`: the Recall Rulebook as an open dataset (CSV + JSONL + datasheet).

## Deploy

**Web app (Streamlit Community Cloud):** set `ANTHROPIC_API_KEY` in the app's Secrets. Optional: `STATS_GIST_ID` and `STATS_TOKEN` to keep usage counts across restarts (make a private gist at gist.github.com with any file, copy its id from the URL, and create a classic GitHub token with only the `gist` scope). Set a monthly spending limit on the API key; the app also caps photo checks per day (`RECALLENS_DAILY_CAP`, default 300) and per visit (10).

**Telegram bot (Render, free):**
1. In Telegram, message @BotFather → `/newbot` → copy the token.
2. render.com → **New → Blueprint** → this repo (uses `render.yaml`). Fill in `TELEGRAM_BOT_TOKEN` and `ANTHROPIC_API_KEY` (and the stats variables if you use them).
3. When it's live, open `https://<your-render-url>/setup?key=<TELEGRAM_WEBHOOK_SECRET>` once (the secret is under the service's Environment tab).
4. Send your bot a photo. On the free plan the first reply after a quiet spell takes about a minute.

## Privacy

Photos are sent to the AI model only to read or compare them; Recallens never stores them. Saved items hold only what was read on the label, inside your own link. Usage counts are anonymous numbers (no photos, names, chat IDs or IP addresses).

## Credits

Recall data from the [CPSC Recalls API](https://www.cpsc.gov/Recalls/CPSC-Recalls-Application-Program-Interface-API-Information). Test photos of ordinary products from Wikimedia Commons (authors and licenses in `data/negatives/manifest.json`). Built with Claude (Claude Code and the Claude API). Recallens is a screening aid, not an official determination; always confirm with the official recall notice.
