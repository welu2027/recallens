"""Recallens on Telegram: send a photo of a label, a product or a listing screenshot, get a verdict back.

Runs as a small web server that Telegram calls (a webhook). Hosted on Render's free plan
(render.yaml); the first reply after a quiet spell is slow while the server wakes up.

Environment:
    TELEGRAM_BOT_TOKEN       from @BotFather
    TELEGRAM_WEBHOOK_SECRET  any long random string (Render generates one)
    ANTHROPIC_API_KEY        same key as the web app
    PUBLIC_URL               the server's https address (Render sets RENDER_EXTERNAL_URL itself)

After deploying, open  <PUBLIC_URL>/setup?key=<TELEGRAM_WEBHOOK_SECRET>  once to connect Telegram.
To try it on your own computer instead:  python -m bot.telegram_bot --poll

Privacy: photos are passed to the AI model to read them and are never stored. Usage counts are
anonymous numbers; chat IDs are kept in memory only, for the per-chat daily limit.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import sys
import threading
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recallens import appearance, cpsc, i18n, match, search, usage  # noqa: E402

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
SECRET = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
PUBLIC_URL = (os.getenv("PUBLIC_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").rstrip("/")
API = f"https://api.telegram.org/bot{TOKEN}"
APP_URL = os.getenv("RECALLENS_APP_URL", "https://recallens-app.streamlit.app/")
PER_CHAT_DAILY = 10
EMOJI = {match.RECALLED: "🔴", match.POSSIBLE: "🟠", match.NO_MATCH: "⚪"}

BOT_TEXT = {
    "welcome": "Hi! I'm Recallens. Send me a photo and I'll check it against U.S. CPSC recalls:\n"
               "• a close-up of the label (model number, date code), or\n"
               "• the whole product, or a screenshot of a secondhand listing.\n"
               "You can also type a brand or product to search recalls.\n\n"
               "Photos are never saved. \"No match found\" never means safe.",
    "checking": "Checking… this takes about 10 seconds.",
    "limit": "That's today's limit for this chat. Try again tomorrow, or search by typing a brand or product.",
    "busy": "Recallens hit today's limit of free checks. Try again tomorrow.",
    "error": "Sorry, I couldn't read that photo. Try again with good light and no glare.",
    "no_results": "No recalls found for that. Try a brand name or a simpler product name.",
    "more": "Full details and saved items:",
}


class Bot:
    def __init__(self):
        self.book = json.loads(Path("data/rulebook.json").read_text())
        self.recalls = {r["recall_id"]: r for r in cpsc.load("data/recalls.json")}
        self.limiter = usage.Limiter(int(os.getenv("RECALLENS_DAILY_CAP", "300")))
        self.per_chat: dict[tuple[int, str], int] = {}
        self.lock = threading.Lock()

    # ---------- Telegram calls ----------
    def call(self, method: str, **params):
        files = params.pop("files", None)
        r = requests.post(f"{API}/{method}", data=params if files else None, json=None if files else params,
                          files=files, timeout=30)
        return r.json() if r.ok else {}

    def send(self, chat_id: int, text: str):
        return self.call("sendMessage", chat_id=chat_id, text=text[:4000], parse_mode="HTML",
                         disable_web_page_preview=True)

    def download_photo(self, file_id: str) -> bytes:
        info = self.call("getFile", file_id=file_id)
        path = info.get("result", {}).get("file_path")
        if not path:
            raise RuntimeError("Telegram didn't return the file")
        r = requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{path}", timeout=30)
        r.raise_for_status()
        return r.content

    # ---------- language ----------
    @staticmethod
    def lang_of(user: dict) -> str:
        code = (user or {}).get("language_code") or "en"
        if code.lower() in ("zh-hant", "zh-tw", "zh-hk"):
            return "zh-Hant"
        base = code.split("-")[0].lower()
        return base or "en"  # unknown codes (e.g. "pl") are translated by the AI on first use

    def t(self, key: str, lang: str) -> str:
        text = BOT_TEXT[key]
        return text if lang == "en" else i18n.translate(text, lang)

    # ---------- handlers ----------
    def allow(self, chat_id: int) -> str | None:
        day = dt.date.today().isoformat()
        with self.lock:
            n = self.per_chat.get((chat_id, day), 0)
            if n >= PER_CHAT_DAILY:
                return "limit"
            if not self.limiter.allow():
                return "busy"
            self.per_chat = {k: v for k, v in self.per_chat.items() if k[1] == day}
            self.per_chat[(chat_id, day)] = n + 1
        return None

    def format_result(self, result: dict, lang: str) -> str:
        T = i18n.strings(lang)
        v = result["verdict"]
        lines = [f"{EMOJI[v]} <b>{html.escape(T.get(v, v))}</b>",
                 html.escape(result["reason"] if lang == "en" else i18n.translate(result["reason"], lang))]
        for c in result["candidates"][:2]:
            e, ru = c["entry"], c["entry"]["rules"]
            r = self.recalls.get(e["recall_id"], {})
            title, hazard, todo = i18n.translate_many([e["title"], ru.get("hazard") or "", ru.get("what_to_do") or ""], lang)
            lines.append(f"\n<b>{html.escape(title)}</b> ({e.get('date', '')})")
            if hazard:
                lines.append(f"{html.escape(T['hazard'])} {html.escape(hazard)}")
            if todo:
                lines.append(f"{html.escape(T['what_to_do'])} {html.escape(todo)}")
            if r.get("url"):
                lines.append(f'<a href="{html.escape(r["url"])}">{html.escape(T["notice_link"])}</a>')
        if v == match.NO_MATCH:
            lines.append("\n" + html.escape(T["nomatch_note"]))
        lines.append(f"\n{html.escape(self.t('more', lang))} {APP_URL}")
        return "\n".join(lines)

    def on_photo(self, chat_id: int, file_id: str, lang: str):
        blocked = self.allow(chat_id)
        if blocked:
            self.send(chat_id, html.escape(self.t(blocked, lang)))
            return
        self.send(chat_id, html.escape(self.t("checking", lang)))
        try:
            photo = self.download_photo(file_id)
            _, result = appearance.check_photo([photo], self.book)
        except Exception as err:
            print(f"[recallens-bot] check failed: {err}", flush=True)
            self.send(chat_id, html.escape(self.t("error", lang)))
            return
        usage.log_event("check", verdict=result["verdict"], mode="telegram", source="telegram", lang=lang)
        self.send(chat_id, self.format_result(result, lang))
        top = (result["candidates"] or [{}])[0]
        img = appearance.thumb(top["photo_key"]) if top.get("photo_key") else None
        if img:
            self.call("sendPhoto", chat_id=chat_id, files={"photo": ("recall.jpg", img, "image/jpeg")},
                      caption=i18n.strings(lang)["recall_photo"])

    def on_text(self, chat_id: int, text: str, lang: str):
        if text.startswith("/start") or text.startswith("/help"):
            usage.log_event("visit", source="telegram", lang=lang)
            self.send(chat_id, html.escape(self.t("welcome", lang)))
            return
        hits = search.search(self.book, text[:100], limit=5)
        usage.log_event("search", hits=len(hits), source="telegram", lang=lang)
        if not hits:
            self.send(chat_id, html.escape(self.t("no_results", lang)))
            return
        titles = i18n.translate_many([e["title"] for e in hits], lang)
        lines = []
        for e, title in zip(hits, titles):
            url = self.recalls.get(e["recall_id"], {}).get("url")
            lines.append(f'• <a href="{html.escape(url)}">{html.escape(title)}</a> ({e.get("date", "")})' if url
                         else f"• {html.escape(title)} ({e.get('date', '')})")
        self.send(chat_id, "\n".join(lines))

    def handle(self, update: dict):
        msg = update.get("message") or update.get("edited_message") or {}
        chat_id = (msg.get("chat") or {}).get("id")
        if not chat_id:
            return
        lang = self.lang_of(msg.get("from"))
        if msg.get("photo"):
            self.on_photo(chat_id, msg["photo"][-1]["file_id"], lang)  # last = largest size
        elif (msg.get("document") or {}).get("mime_type", "").startswith("image/"):
            self.on_photo(chat_id, msg["document"]["file_id"], lang)
        elif msg.get("text"):
            self.on_text(chat_id, msg["text"].strip(), lang)


_bot: Bot | None = None


def bot() -> Bot:
    global _bot
    if _bot is None:
        _bot = Bot()
    return _bot


# ---------- web server (webhook) ----------
def make_app():
    from starlette.applications import Starlette
    from starlette.background import BackgroundTask
    from starlette.requests import Request
    from starlette.responses import JSONResponse, PlainTextResponse
    from starlette.routing import Route

    async def health(_request: Request):
        return PlainTextResponse("Recallens bot is running.")

    async def webhook(request: Request):
        if not SECRET or request.path_params.get("secret") != SECRET or \
                request.headers.get("X-Telegram-Bot-Api-Secret-Token") != SECRET:
            return PlainTextResponse("forbidden", status_code=403)
        update = await request.json()
        # Answer Telegram right away; do the slow work after the response.
        return JSONResponse({"ok": True}, background=BackgroundTask(bot().handle, update))

    async def setup(request: Request):
        if not SECRET or request.query_params.get("key") != SECRET:
            return PlainTextResponse("forbidden", status_code=403)
        if not PUBLIC_URL:
            return PlainTextResponse("Set PUBLIC_URL to this server's https address first.", status_code=400)
        res = bot().call("setWebhook", url=f"{PUBLIC_URL}/telegram/{SECRET}", secret_token=SECRET,
                         allowed_updates=["message", "edited_message"], drop_pending_updates=True)
        bot().call("setMyDescription", description=BOT_TEXT["welcome"][:500])
        return JSONResponse({"setWebhook": res})

    return Starlette(routes=[Route("/", health), Route("/telegram/{secret}", webhook, methods=["POST"]),
                             Route("/setup", setup)])


app = make_app() if os.getenv("RECALLENS_BOT_SERVER", "1") == "1" else None


def poll():
    """Local testing without a server: ask Telegram for new messages in a loop."""
    b = bot()
    b.call("deleteWebhook")
    offset = 0
    print("Polling Telegram. Send your bot a photo. Ctrl+C to stop.")
    while True:
        r = requests.get(f"{API}/getUpdates", params={"timeout": 30, "offset": offset}, timeout=40).json()
        for u in r.get("result", []):
            offset = u["update_id"] + 1
            try:
                b.handle(u)
            except Exception as err:
                print("error:", err)
        time.sleep(0.2)


if __name__ == "__main__":
    if "--poll" in sys.argv:
        poll()
    else:
        print(__doc__)
