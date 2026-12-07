"""Recall identifiability audit: how many recalls can a person check from the product itself?

Uses the Recall Rulebook's "checkability" label for every recall (assigned by the AI from the
notice text, validated by a hand-check: see research/HANDCHECK.md). Writes
research/identifiability.md and research/identifiability.png.

Example:
    python scripts/audit_identifiability.py
"""

import json
from collections import Counter, defaultdict
from pathlib import Path

BOOK = json.loads(Path("data/rulebook.json").read_text())
GROUPS = {
    "Printed codes": ("label", "label_plus_website"),
    "Appearance only": ("by_appearance",),
    "Box or receipt": ("needs_packaging_or_receipt",),
    "Unclear": ("unclear",),
}


def shares(entries):
    c = Counter(e["rules"].get("checkability", "unclear") for e in entries)
    n = sum(c.values()) or 1
    return {g: 100 * sum(c[k] for k in ks) / n for g, ks in GROUPS.items()}, sum(c.values())


def table(title, by):
    lines = [f"### {title}", "", "| | Recalls | " + " | ".join(GROUPS) + " |", "|---|---|" + "---|" * len(GROUPS)]
    for key, entries in by:
        s, n = shares(entries)
        lines.append(f"| {key} | {n} | " + " | ".join(f"{s[g]:.0f}%" for g in GROUPS) + " |")
    return lines + [""]


kids = [e for e in BOOK if e["rules"].get("for_children")]
years = sorted({(e.get("date") or "")[:4] for e in BOOK if e.get("date")})
by_year = defaultdict(list)
by_year_kids = defaultdict(list)
for e in BOOK:
    y = (e.get("date") or "")[:4]
    by_year[y].append(e)
    if e["rules"].get("for_children"):
        by_year_kids[y].append(e)

md = ["# Recall identifiability audit", "",
      f"{len(BOOK)} CPSC recalls ({years[0]}–{years[-1]}), {len(kids)} of them for children's products.", "",
      "**Printed codes:** a model number, serial number or date code on the product identifies affected units "
      "(sometimes plus a lookup on the company's site). **Appearance only:** every unit is recalled, so recognizing "
      "the product is enough, but nothing printed on it confirms it. **Box or receipt:** affected units can only be "
      "told apart with the packaging or purchase records, which secondhand owners rarely have.", "",
      "Labels come from an AI reading each notice; see research/HANDCHECK.md for how well they agree with a human.", ""]
md += table("All recalls vs. children's products", [("All recalls", BOOK), ("Children's products", kids)])
md += table("By year: all recalls", [(y, by_year[y]) for y in years if y])
md += table("By year: children's products", [(y, by_year_kids[y]) for y in years if by_year_kids[y]])
Path("research").mkdir(exist_ok=True)
Path("research/identifiability.md").write_text("\n".join(md))
print("\n".join(md))

try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6.5, 4))
    for label, data in (("All recalls", by_year), ("Children's products", by_year_kids)):
        ys = [y for y in years if y and data[y]]
        ax.plot(ys, [shares(data[y])[0]["Printed codes"] for y in ys], marker="o", label=f"{label}: printed codes")
    ys = [y for y in years if y and by_year_kids[y]]
    ax.plot(ys, [shares(by_year_kids[y])[0]["Appearance only"] for y in ys], marker="s", linestyle="--",
            label="Children's products: appearance only")
    ax.set_ylabel("% of recalls")
    ax.set_ylim(0, 100)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    ax.set_title("Can you tell from the product itself whether it's recalled?")
    fig.tight_layout()
    fig.savefig("research/identifiability.png", dpi=160)
except ImportError:
    pass
