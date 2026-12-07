"""Thin wrapper around the Anthropic API: text or image in, JSON out."""

from __future__ import annotations

import base64
import io
import json
import os
import re

from dotenv import load_dotenv

load_dotenv()

DEFAULT_MODEL = os.getenv("RECALLENS_MODEL", "claude-sonnet-5-5")
TRANSLATE_MODEL = os.getenv("RECALLENS_TRANSLATE_MODEL", "claude-haiku-5-5")  # cheaper model for translations
MAX_SIDE = 1568  # longest image side sent to the model; keeps cost down without losing small print

_client = None


def client():
    global _client
    if _client is None:
        import anthropic

        if not os.getenv("ANTHROPIC_API_KEY"):
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. Copy .env.example to .env and paste your key there."
            )
        _client = anthropic.Anthropic()
    return _client


def image_block(data: bytes) -> dict:
    """Resize (if needed), convert to JPEG and wrap as an API image block."""
    from PIL import Image, ImageOps

    try:  # iPhone photos are often HEIC
        from pillow_heif import register_heif_opener

        register_heif_opener()
    except ImportError:
        pass
    img = Image.open(io.BytesIO(data))
    img = ImageOps.exif_transpose(img)  # respect phone rotation; EXIF (incl. GPS) is dropped below
    img = img.convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": "image/jpeg",
            "data": base64.b64encode(buf.getvalue()).decode(),
        },
    }


def parse_json(text: str):
    """Pull the first JSON object out of a model reply."""
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    if fenced:
        text = fenced.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"No JSON object in model reply: {text[:200]!r}")
    return json.loads(text[start : end + 1])


def ask_json(prompt: str, images: list[bytes] | None = None, max_tokens: int = 1500, model: str | None = None):
    content = [image_block(b) for b in (images or [])]
    content.append({"type": "text", "text": prompt})
    msg = client().messages.create(
        model=model or DEFAULT_MODEL,
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": content}],
    )
    text = "".join(block.text for block in msg.content if getattr(block, "type", "") == "text")
    try:
        return parse_json(text)
    except ValueError:  # includes json.JSONDecodeError: usually an unescaped quote; ask once more
        retry = client().messages.create(
            model=model or DEFAULT_MODEL,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": content},
                      {"role": "assistant", "content": text},
                      {"role": "user", "content": "That wasn't valid JSON. Reply with only the corrected JSON object."}],
        )
        return parse_json("".join(b.text for b in retry.content if getattr(b, "type", "") == "text"))
