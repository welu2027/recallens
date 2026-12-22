"""Read the identifiers printed on a product label from a photo."""

from __future__ import annotations

from . import llm

PROMPT = """These photos show a consumer product and/or its label.

Read every identifier printed on the product and return ONLY a JSON object:
- "brand": brand name, or null
- "product_type": short generic name of the product, or null
- "model_numbers": list of model / item / style numbers, copied exactly as printed
- "serial_numbers": list of serial numbers
- "date_codes": list of manufacture dates or date codes, copied exactly as printed
- "upcs": list of UPC / barcode numbers printed as digits
- "legibility": "clear", "partial" or "unreadable"
- "uncertain": short note on any characters you could not read with confidence
   (e.g. "third character is 0 or O"), or null

Rules: copy codes character for character. Never guess or fill in missing characters;
write ? for a character you cannot read. If a field isn't visible, use an empty list or null.
"""


def read(images: list[bytes]) -> dict:
    data = llm.ask_json(PROMPT, images=images, max_tokens=1500)
    for key in ("model_numbers", "serial_numbers", "date_codes", "upcs"):
        data[key] = [str(x) for x in data.get(key) or [] if x]
    data.setdefault("legibility", "partial")
    return data
