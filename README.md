# Recallens

Snap a product's label and find out if it's been recalled. Recallens reads the model, serial and date code from a photo and checks them against U.S. CPSC recalls.

Answers: **Recalled**, **Possible match** (near match, or only some units are recalled), or **No match found**, which never means safe.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # paste your Anthropic API key into .env (never commit it)
```

## Run

```bash
python scripts/fetch_recalls.py --start 2024-01-01      # download recalls
python scripts/build_rulebook.py --limit 60             # turn notices into checkable rules
python scripts/evaluate.py --n 10 --negatives my_labels # accuracy + false alarms
streamlit run app.py                                    # the app
```

## Credits

Recall data from the [CPSC Recalls API](https://www.cpsc.gov/Recalls/CPSC-Recalls-Application-Program-Interface-API-Information). Built with Claude (Claude Code and the Claude API). Photos are only used to read the label and aren't stored.
