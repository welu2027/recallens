# Recallens

Snap a product's label and Recallens tells you if it's been recalled.

Recallens reads the model number, serial number, date code and UPC from a photo, then checks them against the **Recall Rulebook**: U.S. CPSC recall notices turned into rules a program can check.

Every check ends in one of three answers:

| Verdict | Meaning |
|---|---|
| **Recalled** | The label exactly matches a model in a recall that covers every unit of that model. |
| **Possible match** | A near match (e.g. a worn digit), or your model is in a recall that only covers some serial numbers or date codes. Check the notice. |
| **No match found** | Nothing matched. **This never means the product is safe.** |

## Research question

How many recalls can a parent actually check from the product itself? The rulebook labels every recall as one of:

- `label`: checkable from codes printed on the product
- `label_plus_website`: printed codes plus a lookup on the company's site
- `needs_packaging_or_receipt`: needs the box, packaging or receipt, which used items usually don't have
- `by_appearance`: every unit of a recognizable product, or a banned product type
- `unclear`: the notice doesn't say how to tell

`scripts/build_rulebook.py` prints the breakdown for all recalls and for kids' products.

## Setup (Mac)

```bash
git clone https://github.com/welu2027/recallens && cd recallens
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then open .env and paste your Anthropic API key
```

Never commit `.env` or paste your key anywhere else.

## Run

```bash
python scripts/fetch_recalls.py --start 2024-01-01      # download CPSC recalls -> data/recalls.json
python scripts/build_rulebook.py --limit 60             # AI turns notices into rules -> data/rulebook.json
python scripts/evaluate.py --n 10                       # accuracy on CPSC's own label photos
python scripts/evaluate.py --n 10 --negatives my_labels # + false alarms on labels that aren't recalled
streamlit run app.py                                    # the app, at http://localhost:8501
```

`build_rulebook.py` skips recalls already in the rulebook, so you can grow it a batch at a time (`--limit 200`, then `--limit 500`, ...).

Offline tests (no API key needed): `python -m pytest -q`

## Privacy

Photos are sent to the AI model only to read the label. Recallens doesn't store them, and phone location data (EXIF) is stripped before upload. Photograph only the product, not people or rooms.

## Credits

- Recall data: [U.S. Consumer Product Safety Commission Recalls API](https://www.cpsc.gov/Recalls/CPSC-Recalls-Application-Program-Interface-API-Information)
- Built with Claude (Anthropic): Claude Code for coding, the Claude API for reading labels and recall notices.

Recallens is a screening aid, not an official determination. Always confirm with the official recall notice.
