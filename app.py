"""Recallens web app.  Run:  streamlit run app.py"""

import json
import os
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="Recallens: photo-based recall checker", page_icon="🔎", layout="centered")

# Hosted copy: the API key comes from the host's Secrets panel, never from the code.
try:
    for _k in ("ANTHROPIC_API_KEY", "RECALLENS_MODEL", "RECALLENS_DAILY_CAP"):
        if _k in st.secrets and not os.getenv(_k):
            os.environ[_k] = str(st.secrets[_k])
except Exception:  # running locally without a secrets file: .env is used instead
    pass

from recallens import DISCLAIMER, cpsc, label, match, rules, search, usage, watchlist  # noqa: E402

RULEBOOK = Path("data/rulebook.json")
RECALLS = Path("data/recalls.json")
DAILY_CAP = int(os.getenv("RECALLENS_DAILY_CAP", "300"))  # photo checks per day, all users together
PER_VISIT = 10  # photo checks per visit
COLORS = {match.RECALLED: "red", match.POSSIBLE: "orange", match.NO_MATCH: "gray"}


@st.cache_data
def load_data(_stamp: float):
    book = json.loads(RULEBOOK.read_text()) if RULEBOOK.exists() else []
    recalls = {r["recall_id"]: r for r in cpsc.load(RECALLS)} if RECALLS.exists() else {}
    return book, recalls


@st.cache_resource
def limiter():
    return usage.Limiter(DAILY_CAP)


book, recalls = load_data(RULEBOOK.stat().st_mtime if RULEBOOK.exists() else 0)
ss = st.session_state
ss.setdefault("checks", 0)
ss.setdefault("upload_key", 0)
saved = watchlist.decode(st.query_params.get("saved"))

if not ss.get("visit_logged"):
    usage.log_event("visit", saved_items=len(saved), returning=bool(saved))
    ss.visit_logged = True

st.title("Recallens")
st.write("Is this product recalled? Snap its label, and Recallens checks it against U.S. CPSC recalls.")

if not book:
    st.error("No rulebook yet. Run scripts/fetch_recalls.py and scripts/build_rulebook.py first.")
    st.stop()

st.caption("Why it matters: only 22% of children's products recalled in 2022 were returned, replaced or destroyed "
           "(Kids In Danger). The rest are still in homes and resold secondhand.")


def save_item(reading: dict, verdict: str) -> None:
    items = watchlist.add(watchlist.decode(st.query_params.get("saved")), watchlist.item_from_reading(reading, verdict))
    st.query_params["saved"] = watchlist.encode(items)
    usage.log_event("save", saved_items=len(items))


def recall_card(entry: dict, why: str | None = None, version: dict | None = None, user_photo: bytes | None = None):
    r = recalls.get(entry["recall_id"], {})
    ru = entry["rules"]
    with st.container(border=True):
        st.markdown(f"**{entry['title']}**  \n{entry.get('date', '')}" + (f" · match: {why}" if why else ""))
        photo = (r.get("images") or [{}])[0].get("url")
        if user_photo and photo:
            a, b = st.columns(2)
            a.image(user_photo, caption="Your photo", width="stretch")
            b.image(photo, caption="Recalled product (CPSC photo)", width="stretch")
        elif photo:
            st.image(photo, width=240)
        if version and (version.get("serial_rule") or version.get("date_rule")):
            st.info("Only some units are recalled: "
                    + " ".join(x for x in (version.get("serial_rule"), version.get("date_rule")) if x))
        if ru.get("label_location"):
            st.write(f"**Where to find the code:** {ru['label_location']}")
        if ru.get("hazard"):
            st.write(f"**Hazard:** {ru['hazard']}")
        if ru.get("what_to_do"):
            st.write(f"**What to do:** {ru['what_to_do']}")
        if r.get("url"):
            st.markdown(f"[Read the official CPSC notice]({r['url']})")


def show_result(last: dict) -> None:
    result, reading = last["result"], last["reading"]
    v = result["verdict"]
    st.markdown(f"## :{COLORS[v]}[{v}]")
    st.write(result["reason"])
    if v == match.NO_MATCH:
        st.caption("No match found does not mean safe: some recalls can't be checked from a label, "
                   "and Recallens only knows recalls in its rulebook.")
    if result["retake_photo"]:
        st.warning("The label was hard to read. Retake the photo closer, with good light and no glare.")
    for i, c in enumerate(result["candidates"][:3]):
        recall_card(c["entry"], c["why"], c["version"], last["photo"] if i == 0 else None)
        if i == 0 and v == match.RECALLED:
            break
    with st.expander("What Recallens read on the label"):
        st.json(reading)

    st.divider()
    left, right = st.columns([3, 2])
    with left:
        if ss.pop("flash", None):
            st.success("Saved to **My saved items**. Bookmark this page (or Add to Home Screen) to keep your list.")
        elif st.button("⭐ Save this item and recheck it when new recalls come out", key=f"save{last['id']}"):
            save_item(reading, v)
            ss.flash = True
            st.rerun()
    with right:
        st.write("Was this right?")
        fb = st.feedback("thumbs", key=f"fb{last['id']}")
        if fb is not None and not ss.get(f"fb_logged{last['id']}"):
            usage.log_event("feedback", answer="up" if fb == 1 else "down", verdict=v)
            ss[f"fb_logged{last['id']}"] = True
            st.caption("Thanks! This helps improve Recallens.")
    if st.button("Check another product"):
        ss.pop("last", None)
        ss.upload_key += 1
        st.rerun()


tab_check, tab_search, tab_saved = st.tabs(["Check a label", "Search recalls", f"My saved items ({len(saved)})"])

with tab_check:
    with st.expander("Where's the label? Tips for a good photo"):
        st.markdown(
            "- **Look underneath, on the back, or inside the battery door.** Kids' clothing and sleep products "
            "usually have a sewn-in tag; chargers and power banks have printing near the plug.\n"
            "- **Get close, with good light and no glare.** The model number, date code and UPC should be sharp.\n"
            "- **Add a second photo of the whole product** if you can. It helps when the label is worn."
        )
    use_camera = st.toggle("Use my camera instead of uploading")
    if use_camera:
        shot = st.camera_input("Take a photo of the label", key=f"cam{ss.upload_key}")
        images = [shot.getvalue()] if shot else []
    else:
        uploads = st.file_uploader(
            "Label photo (plus an optional photo of the whole product)",
            type=["jpg", "jpeg", "png", "webp", "heic"],
            accept_multiple_files=True,
            key=f"up{ss.upload_key}",
        )
        images = [f.getvalue() for f in uploads or []]

    if images and st.button("Check for recalls", type="primary"):
        if ss.checks >= PER_VISIT:
            st.warning(f"That's {PER_VISIT} checks this visit. Reload the page to keep going.")
        elif not limiter().allow():
            st.warning("Recallens hit today's limit of free checks. Try again tomorrow, or use **Search recalls**, "
                       "which has no limit.")
        else:
            with st.spinner("Reading the label..."):
                try:
                    reading = label.read(images[:3])
                except Exception as err:
                    st.error(f"Couldn't read the photo: {err}")
                    st.stop()
            ss.checks += 1
            result = match.verdict(reading, book)
            ss.last = {"id": f"{ss.upload_key}-{ss.checks}", "reading": reading, "result": result, "photo": images[0]}
            usage.log_event("check", verdict=result["verdict"], photos=len(images[:3]),
                            candidates=len(result["candidates"]), retake=result["retake_photo"])
    if ss.get("last"):
        show_result(ss.last)

with tab_search:
    q = st.text_input("Brand, product or model number", placeholder="e.g. Fisher-Price sleeper, power bank, A1263")
    kids = st.toggle("Kids' products only")
    if q:
        hits = search.search(book, q, kids_only=kids)
        usage.log_event("search", hits=len(hits))
        st.write(f"{len(hits)} recall{'s' if len(hits) != 1 else ''} found" + (" (showing 20)" if len(hits) == 20 else ""))
        for e in hits:
            recall_card(e)
    else:
        rows = search.recent(book, days=30, kids_only=kids)
        if not rows:  # rulebook not refreshed lately: show the newest instead
            rows = sorted(book, key=lambda e: e.get("date") or "", reverse=True)[:10]
            st.subheader("Newest recalls")
        else:
            st.subheader(f"New in the last 30 days ({len(rows)})")
        for e in rows[:15]:
            recall_card(e)

with tab_saved:
    if not saved:
        st.write("Nothing saved yet. After you check a product, tap **Save this item**. "
                 "Every time you open Recallens, your saved items are rechecked against the newest recalls.")
    else:
        st.write("Rechecked just now against the newest recalls. **Bookmark this page** to keep your list: "
                 "it lives only in this page's link, never on our side.")
        for idx, item in enumerate(saved):
            now = watchlist.recheck(item, book)
            v = now["verdict"]
            changed = v != item.get("v")
            with st.container(border=True):
                st.markdown(f"**{watchlist.label(item)}**  \nSaved {item.get('s', '')} · now: :{COLORS[v]}[{v}]"
                            + (" · **changed since you saved it**" if changed else ""))
                if v != match.NO_MATCH and now["candidates"]:
                    top = now["candidates"][0]
                    r = recalls.get(top["entry"]["recall_id"], {})
                    st.write(f"Closest recall: {top['entry']['title']}")
                    if r.get("url"):
                        st.markdown(f"[Read the official CPSC notice]({r['url']})")
                if st.button("Remove", key=f"rm{idx}"):
                    rest = saved[:idx] + saved[idx + 1:]
                    if rest:
                        st.query_params["saved"] = watchlist.encode(rest)
                    else:
                        del st.query_params["saved"]
                    st.rerun()
        usage.log_event("saved_view", saved_items=len(saved))

with st.sidebar:
    st.header("About Recallens")
    s = rules.summarize(book)
    st.metric("Recalls in the rulebook", s["recalls"])
    st.caption(f"{s['checkable_from_product']}% of them can be checked from the product itself. "
               "The rest need the box, the receipt or a company website.")
    st.markdown(
        "**How it works:** an AI model reads the codes printed on your label, then Recallens compares them "
        "with rules extracted from every CPSC recall notice.\n\n"
        "**Privacy:** photos are sent to the AI model only to read the label, and Recallens never stores them. "
        "No account, no tracking cookies.\n\n"
        "**Data:** [CPSC Recalls API](https://www.cpsc.gov/Recalls/CPSC-Recalls-Application-Program-Interface-API-Information). "
        "Built by a high school student with Claude. [Code on GitHub](https://github.com/welu2027/recallens)"
    )

st.divider()
st.caption(DISCLAIMER + " Photos aren't saved.")
