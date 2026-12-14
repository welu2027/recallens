"""Write data/i18n/<code>.json for every interface language that isn't written out in recallens/i18n.py.

Uses the AI once per language. Native speakers can then fix the JSON files by hand; reruns skip
languages that already have a file unless you pass --force.

Example:
    python scripts/translate_ui.py
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recallens import i18n  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--force", action="store_true")
args = p.parse_args()

i18n.I18N_DIR.mkdir(parents=True, exist_ok=True)
for code, name in i18n.ENGLISH_NAMES.items():
    if code in i18n.BUILT_IN:
        continue
    f = i18n.I18N_DIR / f"{code}.json"
    if f.exists() and not args.force:
        print(f"  {code}: already there")
        continue
    table = i18n.ai_translate_table(name)
    missing = [k for k in i18n.EN if k not in table]
    bad = [k for k in i18n.EN if k in table and i18n.EN[k].count("{") != str(table[k]).count("{")]
    for k in bad:  # a broken {placeholder} would crash the app: fall back to English for that string
        table.pop(k)
    f.write_text(json.dumps({k: table[k] for k in i18n.EN if k in table}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  {code}: {len(table)} strings ({len(missing)} missing, {len(bad)} with broken placeholders -> English)")
