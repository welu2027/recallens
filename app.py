"""Recallens web app.  Run:  streamlit run app.py"""

import json
import os
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="Recallens: photo-based recall checker", page_icon="🔎", layout="centered")

# Hosted copy: keys come from the host's Secrets panel, never from the code.
try:
    for _k in ("ANTHROPIC_API_KEY", "RECALLENS_MODEL", "RECALLENS_DAILY_CAP", "STATS_GIST_ID", "STATS_TOKEN"):
        if _k in st.secrets and not os.getenv(_k):
            os.environ[_k] = str(st.secrets[_k])
except Exception:  # running locally without a secrets file: .env is used instead
    pass

from recallens import appearance, cpsc, i18n, label, match, search, usage, watchlist  # noqa: E402

RULEBOOK = Path("data/rulebook.json")
RECALLS = Path("data/recalls.json")
DAILY_CAP = int(os.getenv("RECALLENS_DAILY_CAP", "300"))  # photo checks per day, all users together
PER_VISIT = 10  # photo checks per visit
COLORS = {match.RECALLED: "red", match.POSSIBLE: "orange", match.NO_MATCH: "gray"}
OTHER = "__other__"


@st.cache_data
def load_data(_stamp: float):
    book = json.loads(RULEBOOK.read_text()) if RULEBOOK.exists() else []
    recalls = {r["recall_id"]: r for r in cpsc.load(RECALLS)} if RECALLS.exists() else {}
    return book, recalls


@st.cache_resource
def limiter():
    return usage.Limiter(DAILY_CAP)


@st.cache_data(show_spinner=False)
def ui(lang: str) -> dict:
    return i18n.strings(lang)


@st.cache_data(show_spinner=False, max_entries=500)
def tr(texts: tuple, lang: str) -> list:
    return i18n.translate_many(list(texts), lang)


book, recalls = load_data(RULEBOOK.stat().st_mtime if RULEBOOK.exists() else 0)
ss = st.session_state
ss.setdefault("checks", 0)
ss.setdefault("upload_key", 0)
qp = st.query_params
saved = watchlist.decode(qp.get("saved"))

# ---------- public usage page: ?stats=1 ----------
if qp.get("stats"):
    st.title("Recallens usage")
    totals = usage.stats().totals()
    if not totals:
        st.write("No saved usage counts yet (or the stats store isn't configured).")
    else:
        s = usage.summarize(totals)
        a, b, c, d = st.columns(4)
        a.metric("Visits", s.get("visit", 0))
        b.metric("Returning visits", s.get("visit:returning", 0))
        c.metric("Photo checks", s.get("check", 0))
        d.metric("Searches", s.get("search", 0))
        a.metric("Saved items", s.get("save", 0))
        b.metric("Thumbs up", s.get("feedback:up", 0))
        c.metric("Thumbs down", s.get("feedback:down", 0))
        d.metric("Active days", s.get("active_days", 0))
        st.caption("Anonymous counts only: no photos, names or IP addresses. Visits are browser sessions; "
                   "returning visits are opened from a saved-items link.")
        st.dataframe([{"date": day, **events} for day, events in sorted(totals.items(), reverse=True)],
                     hide_index=True)
    st.stop()

# ---------- language (kept in the link, so bookmarks remember it) ----------
codes = list(i18n.LANGS) + [OTHER]
cur = qp.get("lang", "en")
head, pick = st.columns([3, 2])
with pick:
    choice = st.selectbox("Language", codes, index=codes.index(cur) if cur in codes else codes.index(OTHER),
                          label_visibility="collapsed", format_func=lambda c: i18n.LANGS.get(c, "Other language…"))
    if choice == OTHER:
        typed = st.text_input("Other language", value="" if cur in i18n.LANGS else cur,
                              placeholder="Type a language, e.g. Polish", label_visibility="collapsed")
        lang = typed.strip()[:40] or "en"
    else:
        lang = choice
if cur != lang:
    if lang == "en":
        del qp["lang"]
    else:
        qp["lang"] = lang
with st.spinner("Translating…" if lang not in i18n.BUILT_IN else ""):
    T = ui(lang)

if not ss.get("visit_logged"):
    usage.log_event("visit", saved_items=len(saved), returning=bool(saved), lang=lang)
    ss.visit_logged = True

with head:
    st.title("Recallens")
st.write(T["tagline"])
st.caption(T["why"])

if not book:
    st.error("No rulebook yet. Run scripts/fetch_recalls.py and scripts/build_rulebook.py first.")
    st.stop()


def vname(v: str) -> str:
    return T.get(v, v)


def save_item(reading: dict, verdict: str) -> None:
    items = watchlist.add(watchlist.decode(qp.get("saved")), watchlist.item_from_reading(reading, verdict))
    qp["saved"] = watchlist.encode(items)
    usage.log_event("save", saved_items=len(items))


def recall_cards(entries: list[dict], whys=None, versions=None, user_photo: bytes | None = None,
                 photo_keys=None) -> None:
    """Show recalls. When the interface isn't English, their text is translated in one batch."""
    fields = []
    for e in entries:
        ru = e["rules"]
        fields += [e.get("title") or "", ru.get("label_location") or "", ru.get("hazard") or "", ru.get("what_to_do") or ""]
    if lang != "en" and entries:
        with st.spinner("…"):
            fields = tr(tuple(fields), lang)
        st.caption(T["translated_note"])
    n = len(entries)
    whys, versions, photo_keys = whys or [None] * n, versions or [None] * n, photo_keys or [None] * n
    for i, e in enumerate(entries):
        title, where, hazard, todo = fields[4 * i: 4 * i + 4]
        r = recalls.get(e["recall_id"], {})
        with st.container(border=True):
            st.markdown(f"**{title}**  \n{e.get('date', '')}" + (f" · {T['match']}: {whys[i]}" if whys[i] else ""))
            local = appearance.thumb(photo_keys[i]) if photo_keys[i] else None
            photo = local or (r.get("images") or [{}])[0].get("url")
            if user_photo and photo:
                a, b = st.columns(2)
                a.image(user_photo, caption=T["your_photo"], width="stretch")
                b.image(photo, caption=T["recall_photo"], width="stretch")
            elif photo:
                st.image(photo, width=240)
            v = versions[i]
            if v and (v.get("serial_rule") or v.get("date_rule")):
                st.info(T["only_some"] + " " + " ".join(x for x in (v.get("serial_rule"), v.get("date_rule")) if x))
            if where:
                st.write(f"**{T['where_code']}** {where}")
            if hazard:
                st.write(f"**{T['hazard']}** {hazard}")
            if todo:
                st.write(f"**{T['what_to_do']}** {todo}")
            if r.get("url"):
                st.markdown(f"[{T['notice_link']}]({r['url']})")


def show_result(last: dict) -> None:
    result, reading = last["result"], last["reading"]
    v = result["verdict"]
    st.markdown(f"## :{COLORS[v]}[{vname(v)}]")
    st.write(result["reason"] if lang == "en" else tr((result["reason"],), lang)[0])
    if v == match.NO_MATCH:
        st.caption(T["nomatch_note"])
    if result.get("retake_photo"):
        st.warning(T["retake"])
    cands = result["candidates"][:1] if v == match.RECALLED else result["candidates"][:3]
    if cands:
        recall_cards([c["entry"] for c in cands], whys=[c["why"] for c in cands],
                     versions=[c["version"] for c in cands], user_photo=last["photo"],
                     photo_keys=[c.get("photo_key") for c in cands])
    with st.expander(T["read_expander"]):
        st.json(reading)

    st.divider()
    left, right = st.columns([3, 2])
    with left:
        if ss.pop("flash", None):
            st.success(T["saved_ok"])
        elif st.button("⭐ " + T["save_btn"], key=f"save{last['id']}"):
            save_item(reading, v)
            ss.flash = True
            st.rerun()
    with right:
        st.write(T["was_right"])
        fb = st.feedback("thumbs", key=f"fb{last['id']}")
        if fb is not None and not ss.get(f"fb_logged{last['id']}"):
            usage.log_event("feedback", answer="up" if fb == 1 else "down", verdict=v, mode=last.get("mode", "label"))
            ss[f"fb_logged{last['id']}"] = True
            st.caption(T["thanks"])
    if st.button(T["check_another"]):
        ss.pop("last", None)
        ss.upload_key += 1
        st.rerun()


tab_check, tab_search, tab_saved = st.tabs([T["tab_check"], T["tab_search"], T["tab_saved"].format(n=len(saved))])

with tab_check:
    mode = st.radio(T["mode_q"], ["label", "product"],
                    format_func=lambda m: T["mode_label"] if m == "label" else T["mode_product"])
    with st.expander(T["tips_title"]):
        st.markdown(T["tips_body"])
    if st.toggle(T["use_camera"]):
        shot = st.camera_input(T["camera_label"], key=f"cam{ss.upload_key}")
        images = [shot.getvalue()] if shot else []
    else:
        uploads = st.file_uploader(T["upload_label"], type=["jpg", "jpeg", "png", "webp", "heic"],
                                   accept_multiple_files=True, key=f"up{ss.upload_key}")
        images = [f.getvalue() for f in uploads or []]

    if images and st.button(T["check_btn"], type="primary"):
        if ss.checks >= PER_VISIT:
            st.warning(T["visit_limit"].format(n=PER_VISIT))
        elif not limiter().allow():
            st.warning(T["daily_limit"])
        else:
            try:
                with st.spinner(T["reading"] if mode == "label" else T["comparing"]):
                    if mode == "label":
                        reading = label.read(images[:3])
                        result = match.verdict(reading, book)
                    else:
                        reading, result = appearance.check_photo(images[:3], book)
            except Exception as err:
                st.error(T["read_error"].format(err=err))
                st.stop()
            ss.checks += 1
            ss.last = {"id": f"{ss.upload_key}-{ss.checks}", "reading": reading, "result": result,
                       "photo": images[0], "mode": mode}
            usage.log_event("check", verdict=result["verdict"], photos=len(images[:3]), mode=mode, lang=lang,
                            candidates=len(result["candidates"]), retake=bool(result.get("retake_photo")))
    if ss.get("last"):
        show_result(ss.last)

with tab_search:
    q = st.text_input(T["search_label"], placeholder=T["search_ph"])
    kids = st.toggle(T["kids_only"])
    if q:
        hits = search.search(book, q, kids_only=kids)
        usage.log_event("search", hits=len(hits), lang=lang)
        st.write(T["n_found"].format(n=len(hits)))
        recall_cards(hits)
    else:
        rows = search.recent(book, days=30, kids_only=kids)
        if not rows:  # rulebook not refreshed lately: show the newest instead
            rows = sorted(book, key=lambda e: e.get("date") or "", reverse=True)[:10]
            st.subheader(T["newest"])
        else:
            st.subheader(T["new_30"].format(n=len(rows)))
        recall_cards(rows[:15])

with tab_saved:
    if not saved:
        st.write(T["saved_empty"])
    else:
        st.write(T["saved_intro"])
        for idx, item in enumerate(saved):
            now = watchlist.recheck(item, book)
            v = now["verdict"]
            changed = v != item.get("v")
            with st.container(border=True):
                st.markdown(f"**{watchlist.label(item)}**  \n{T['saved_on'].format(date=item.get('s', ''))} · "
                            f"{T['now']}: :{COLORS[v]}[{vname(v)}]" + (f" · **{T['changed']}**" if changed else ""))
                if v != match.NO_MATCH and now["candidates"]:
                    top = now["candidates"][0]
                    r = recalls.get(top["entry"]["recall_id"], {})
                    title = top["entry"]["title"] if lang == "en" else tr((top["entry"]["title"],), lang)[0]
                    st.write(f"{T['closest']} {title}")
                    if r.get("url"):
                        st.markdown(f"[{T['notice_link']}]({r['url']})")
                if st.button(T["remove"], key=f"rm{idx}"):
                    rest = saved[:idx] + saved[idx + 1:]
                    if rest:
                        qp["saved"] = watchlist.encode(rest)
                    else:
                        del qp["saved"]
                    st.rerun()
        usage.log_event("saved_view", saved_items=len(saved))

with st.sidebar:
    st.header(T["about"])
    st.markdown(T["how"] + "\n\n" + T["privacy"] + "\n\n" + T["data"] +
                " [CPSC Recalls API](https://www.cpsc.gov/Recalls/CPSC-Recalls-Application-Program-Interface-API-Information).")

st.divider()
st.caption(T["disclaimer"])
