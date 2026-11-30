"""Recallens web app.  Run:  streamlit run app.py"""

import json
from pathlib import Path

import streamlit as st

from recallens import DISCLAIMER, cpsc, label, match, rules

st.set_page_config(page_title="Recallens", page_icon="🔎", layout="centered")

RULEBOOK = Path("data/rulebook.json")
RECALLS = Path("data/recalls.json")


@st.cache_data
def load_data():
    book = json.loads(RULEBOOK.read_text()) if RULEBOOK.exists() else []
    recalls = {r["recall_id"]: r for r in cpsc.load(RECALLS)} if RECALLS.exists() else {}
    return book, recalls


book, recalls = load_data()

st.title("Recallens")
st.write("Snap a product's label and check it against U.S. CPSC recalls.")

if not book:
    st.error("No rulebook yet. Run scripts/fetch_recalls.py and scripts/build_rulebook.py first.")
    st.stop()

with st.sidebar:
    s = rules.summarize(book)
    st.metric("Recalls in the rulebook", s["recalls"])
    st.caption(f"{s['checkable_from_product']}% can be checked from the product itself")
    st.caption("Photos are sent to an AI model to read the label and are not stored by Recallens.")

tab_upload, tab_camera = st.tabs(["Upload photos", "Use camera"])
with tab_upload:
    uploads = st.file_uploader(
        "Label photo (plus an optional photo of the whole product)",
        type=["jpg", "jpeg", "png", "webp", "heic"],
        accept_multiple_files=True,
    )
with tab_camera:
    shot = st.camera_input("Take a photo of the label")

images = [f.getvalue() for f in uploads or []] + ([shot.getvalue()] if shot else [])

if images and st.button("Check for recalls", type="primary"):
    with st.spinner("Reading the label..."):
        try:
            reading = label.read(images[:3])
        except Exception as err:
            st.error(f"Couldn't read the photo: {err}")
            st.stop()
    result = match.verdict(reading, book)

    color = {"Recalled": "red", "Possible match": "orange", "No match found": "gray"}[result["verdict"]]
    st.markdown(f"## :{color}[{result['verdict']}]")
    st.write(result["reason"])
    if result["retake_photo"]:
        st.warning("The label was hard to read. Retake the photo closer, with good light and no glare.")

    with st.expander("What Recallens read on the label"):
        st.json(reading)

    for i, c in enumerate(result["candidates"][:3]):
        entry, r = c["entry"], recalls.get(c["entry"]["recall_id"], {})
        ru = entry["rules"]
        with st.container(border=True):
            st.markdown(f"**{entry['title']}**  \n{entry['date']} · match: {c['why']}")
            if r.get("images"):
                st.image(r["images"][0]["url"], width=220)
            if c["version"] and (c["version"].get("serial_rule") or c["version"].get("date_rule")):
                st.info(
                    "Only some units are recalled: "
                    + " ".join(x for x in (c["version"].get("serial_rule"), c["version"].get("date_rule")) if x)
                )
            if ru.get("hazard"):
                st.write(f"**Hazard:** {ru['hazard']}")
            if ru.get("what_to_do"):
                st.write(f"**What to do:** {ru['what_to_do']}")
            if r.get("url"):
                st.markdown(f"[Read the official CPSC notice]({r['url']})")
        if i == 0 and result["verdict"] == "Recalled":
            break

st.divider()
st.caption(DISCLAIMER)
