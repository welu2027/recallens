# Recallens

Snap a product's label and find out if it's been recalled. Recallens reads the model, serial and date code from a photo and checks them against U.S. CPSC recalls.

Answers: **Recalled**, **Possible match** (near match, or only some units are recalled), or **No match found**, which never means safe.

**Try it:** _link coming once deployed_

## What it does

- **Check a label:** upload or take a photo; an AI model reads the codes, and Recallens matches them against the Recall Rulebook. Recall photos are shown next to yours.
- **Search recalls:** by brand, product or model number, for free, with no photo. Shows recalls from the last 30 days by default.
- **My saved items:** save a product after checking it. Every time you open your bookmarked link, saved items are rechecked against the newest recalls. The list lives only in the link (no accounts, nothing stored on a server).
- **Stays current:** a daily GitHub Action downloads new CPSC recalls, turns them into rules and commits them; the host redeploys automatically.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # paste your Anthropic API key into .env (never commit it)
```

## Run

```bash
python scripts/fetch_recalls.py --start 2024-01-01      # download recalls
python scripts/build_rulebook.py                        # turn every notice into checkable rules (8 at a time)
streamlit run app.py                                    # the app
```

## Testing (results are in [RESULTS.md](RESULTS.md))

```bash
python scripts/make_split.py --n 50      # freeze a held-out set (already done: data/test_split.json)
python scripts/evaluate.py --split data/test_split.json --negatives my_labels/ --runs 3
python -m pytest -q                      # offline unit tests
```

The held-out set was frozen and committed before any results on it were seen. It excludes the 10 recalls used for tuning in week 1. Current Claude models don't take a temperature setting, so each evaluation runs 3 times and reports the range.

## Deploy (Streamlit Community Cloud)

1. share.streamlit.io → **Create app** → this repo, branch `main`, file `app.py`.
2. **Advanced settings → Secrets:** paste `ANTHROPIC_API_KEY = "..."` (see `.streamlit/secrets.toml.example`).
3. Set a monthly spending limit on the API key in the Anthropic Console. The app also caps photo checks per day (`RECALLENS_DAILY_CAP`, default 300) and per visit (10).
4. For daily updates, add the same key as a GitHub Actions secret named `ANTHROPIC_API_KEY`.

## Privacy

Photos are sent to the AI model only to read the label; Recallens never stores them. Saved items hold only what was read on the label (brand, product type, model numbers), inside your own link. The hosted app logs anonymous counts (checks, verdicts, thumbs up/down), never photos or personal information.

## Credits

Recall data from the [CPSC Recalls API](https://www.cpsc.gov/Recalls/CPSC-Recalls-Application-Program-Interface-API-Information). Built with Claude (Claude Code and the Claude API). Recallens is a screening aid, not an official determination; always confirm with the official recall notice.
