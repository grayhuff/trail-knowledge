import base64
import html
import importlib.util
import os
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import requests
import streamlit as st

from catalog import ROOT, read_parks, read_table
from notices import fetch_park_notices, supports_live_notices
from scripts.setup_models import ensure_models

st.set_page_config(
    page_title="Trail Knowledge | Appalachian field guide",
    page_icon="🌲",
    layout="centered",
)
st.markdown(
    """
<style>
.stMainBlockContainer {max-width:57rem;padding-top:2.1rem;padding-bottom:3rem}
[data-testid="stSidebar"] {border-right:1px solid #cfd9ce}
[data-testid="stSidebar"] h2 {font: 600 1.4rem Georgia,serif; color:#233d32}
[data-testid="stSidebar"] a, .stMain a {text-underline-offset:.2em}
.stButton button {text-align:start;min-height:2.8rem;border-radius:.5rem}
.stButton button:active {transform:scale(.985)}
.trail-banner {display:grid;grid-template-columns:1.4fr 1fr;align-items:center;gap:1.7rem;
  padding:1.2rem 0 1.7rem;border-bottom:1px solid #cbd4c8}
.trail-banner h1 {font:500 clamp(2.9rem,6vw,4.35rem)/.96 Georgia,serif;letter-spacing:-.055em;margin:.5rem 0 .8rem;padding:0;color:#203d31}
.trail-banner p {font-size:1.04rem;line-height:1.55;max-width:30rem;margin:0;color:#405549}
.trail-banner figure {margin:0;min-width:0}
.trail-banner img {display:block;width:100%;aspect-ratio:2.55;object-fit:cover;border-radius:.35rem}
.trail-banner figcaption {font-size:.74rem;color:#526357;margin-top:.2rem}
.trail-banner figcaption a {color:inherit}
.area-heading {font:500 2.05rem/1.12 Georgia,serif;letter-spacing:-.035em;color:#203d31;margin:1rem 0 .3rem}
.stButton button:focus-visible, .stMain a:focus-visible {outline:3px solid #285b49;outline-offset:3px}
@media (max-width:700px){.trail-banner{grid-template-columns:minmax(0,1fr);gap:.7rem;padding:.3rem 0 1rem}
.stMainBlockContainer{padding-inline:1.1rem;padding-top:2.8rem}}
@media(prefers-reduced-motion:reduce){.stButton button:active{transform:none}}
</style>""",
    unsafe_allow_html=True,
)

PARKS = read_parks()
PAGES = read_table("sources.tsv")
PASSAGES = read_table("passages.tsv")
SUGGESTIONS = {
    "smokies": [
        "Which trails can I hike with my dog?",
        "How tall is Kuwohi (formerly Clingmans Dome) and how long is the walk?",
    ],
    "shenandoah": [
        "Do I need a ticket for Old Rag in July?",
        "How should I store food and toiletries in bear country?",
    ],
    "linville": [
        "What is the group size limit and stay limit for camping?",
        "Can I ride a bicycle or fly a drone in the wilderness?",
    ],
    "grandfather": [
        "Which backcountry campsites prohibit campfires?",
        "Which peak is the highest on Grandfather Mountain?",
    ],
    "jefferson": [
        "Can I camp overnight at Mount Jefferson?",
        "Which hikes are featured here?",
    ],
    "hanging": [
        "How long is the Moore's Wall Loop Trail and what is at the summit?",
        "Where do I park for Lower Cascades?",
    ],
    "pilot": [
        "What permits are required for rock climbing?",
        "Which trails allow horses?",
    ],
    "grayson": [
        "How long is the hike to Mount Rogers from Grayson Highlands?",
        "Can I sleep in my car in the backpacker lot?",
    ],
    "newriver": [
        "Where is hunting allowed or prohibited?",
        "Can I bring my dog on trails and inside visitor centers?",
    ],
    "shining": [
        "Do I need a bear canister to camp overnight, or can I hang a bear bag?",
        "Are campfires allowed in Shining Rock Wilderness?",
    ],
    "mitchell": [
        "Can I park overnight to backpack in Pisgah National Forest?",
        "What is the camping season for the walk-in sites?",
    ],
    "stone": [
        "What permits are required to rock climb at Stone Mountain?",
        "Do hike-in backpack sites allow after-hours access like the family campground?",
    ],
}


@st.cache_resource(show_spinner=False, max_entries=1)
def get_encoder():
    import engine

    path = os.getenv("TRAIL_ENCODER_DIR")
    if not path:
        ensure_models()
        path = ROOT / "models/encoder"
    return engine.load_encoder(path)


@st.cache_resource(show_spinner=False, max_entries=1)
def get_index(sources, passages, parks, engine_revision):
    # Community Cloud can rerun this script while retaining imported modules.
    # Reload the retrieval code when a new index is built for this release.
    import engine

    index_class = importlib.reload(engine).TrailIndex
    return index_class(
        encoder=get_encoder(), sources=sources, passages=passages, parks=parks
    )


@st.cache_data(show_spinner=False)
def load_photo_data(filename):
    return base64.b64encode((ROOT / "assets" / filename).read_bytes()).decode()


@st.cache_resource
def get_writer(path, verifier):
    from writer import LocalWriter

    return LocalWriter(path, verifier)


@st.cache_data(ttl=300, show_spinner=False)
def get_alerts(code):
    r = requests.get(
        "https://developer.nps.gov/api/v1/alerts",
        params={"parkCode": code, "limit": 50},
        headers={"X-Api-Key": os.environ["NPS_API_KEY"]},
        timeout=12,
    )
    r.raise_for_status()
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"), r.json()["data"]


@st.cache_data(ttl=300, show_spinner=False)
def get_live_notices(park_key, area_data):
    return fetch_park_notices(area_data)


with st.sidebar:
    st.header("Field guide")
    park = st.selectbox("Hiking area", PARKS, format_func=lambda k: PARKS[k]["name"])
    area = PARKS[park]
    st.caption(area["state"])
    st.link_button("Official park notices", area["conditions"])
    writer_path = Path(os.getenv("TRAIL_WRITER_PATH", ROOT / "models/qwen.gguf"))
    verifier_dir = Path(os.getenv("TRAIL_VERIFIER_DIR", ROOT / "models/verifier"))
    has_writer = (
        writer_path.is_file()
        and (verifier_dir / "model_quantized.onnx").is_file()
        and importlib.util.find_spec("llama_cpp")
    )
    use_writer = bool(has_writer) and st.toggle(
        "Use local Qwen",
        value=True,
        help="Generate a short answer and check it against its source.",
    )
    st.divider()
    st.write("**Source snapshot**")
    latest_review = datetime.fromisoformat(max(page["reviewed"] for page in PAGES))
    st.caption(
        f"{len(PAGES)} sources across {len(PARKS)} areas. Latest review {latest_review:%B %d, %Y}."
    )
    st.caption("Check official notices for closures, weather and water levels.")
    if area.get("nps") and os.getenv("NPS_API_KEY"):
        if st.button("Load NPS alerts"):
            try:
                with st.spinner("Checking NPS alerts…"):
                    when, alerts = get_alerts(area["nps"])
                st.caption(f"Fetched {when}")
                if not alerts:
                    st.write(
                        "The feed returned no alerts. Check official park notices for conditions."
                    )
                for alert in alerts:
                    st.text(alert["title"])
                    st.caption(alert.get("description", ""))
            except (requests.RequestException, ValueError, KeyError):
                st.warning(
                    "The NPS feed is unavailable. Use the official notices link above."
                )
    elif supports_live_notices(area):
        if st.button("Load live notices"):
            try:
                with st.spinner("Checking official notices…"):
                    when, alerts = get_live_notices(park, area)
                st.caption(f"Fetched {when}")
                if not alerts:
                    st.write(
                        "No active alert banners were parsed. Check official park notices for full conditions."
                    )
                for alert in alerts:
                    if alert["title"]:
                        st.text(alert["title"])
                    if alert["description"]:
                        st.caption(alert["description"])
            except (requests.RequestException, ValueError):
                st.warning(
                    "Live notices are unavailable right now. Use the official notices link above."
                )

photo = area["photo"]
image_data = load_photo_data(photo["file"])
st.markdown(
    f"""<div class="trail-banner"><div><h1>Trail Knowledge</h1>
<p>Find a hike, plan where to park, and check fees and trail rules in the southern Appalachians.</p></div>
<figure><img src="data:image/jpeg;base64,{image_data}" alt="{html.escape(photo["alt"])}">
<figcaption>{html.escape(photo["view"])} · <a href="{html.escape(photo["source"])}" target="_blank" rel="noopener noreferrer">{html.escape(photo["credit"])}</a></figcaption></figure></div>""",
    unsafe_allow_html=True,
)

ask, visit, sources = st.tabs(["Ask the guide", "Plan your visit", "Source library"])
history = st.session_state.setdefault("history", {}).setdefault(park, [])


def show_turn(turn):
    q, a = turn
    with st.chat_message("user"):
        st.text(q)
    with st.chat_message("assistant"):
        if a.message:
            st.write(a.message)
        if a.citations:
            for i, c in enumerate(a.citations, 1):
                if not a.message:
                    st.markdown(c["passage"].replace("$", r"\$"))
                st.markdown(f"[{i} · {c['title']}]({c['url']})")
                with st.expander("Inspect source passage"):
                    st.write(f"**{c['heading']}**")
                    st.caption("Publisher excerpt")
                    st.write(f"“{c['excerpt']}”")
                    st.caption("Indexed field note")
                    st.markdown(c["passage"].replace("$", r"\$"))
                    st.caption(
                        f"{PARKS[a.park]['name']} · Reviewed {c['reviewed']}"
                        + (
                            f" · Publisher date {c['published_or_updated']}"
                            if c["published_or_updated"]
                            else ""
                        )
                    )
            st.caption(a.mode)
        else:
            st.markdown(
                f"[{PARKS[a.park]['name']} · Official information]({PARKS[a.park]['conditions']})"
            )
            if a.status == "conditions" and a.park == "linville":
                st.markdown(
                    "[Linville Falls · NPS trail status map]"
                    "(https://www.nps.gov/blri/planyourvisit/linville-falls-trails.htm)"
                )
            elif a.status == "conditions" and a.park in {"shining", "mitchell"}:
                st.markdown(
                    "[Blue Ridge Parkway · NPS road closures]"
                    "(https://www.nps.gov/blri/planyourvisit/roadclosures.htm)"
                )


with ask:
    st.markdown(
        f'<h2 class="area-heading">{html.escape(area["name"])}</h2>',
        unsafe_allow_html=True,
    )
    suggestion = None
    if not history:
        st.caption("Start with a question or choose one below.")
        prompts = SUGGESTIONS.get(
            park, ["Where do I park?", "What does it cost to get in?"]
        )
        columns = st.columns(len(prompts))
        for j, label in enumerate(prompts):
            if columns[j].button(label, width="stretch"):
                suggestion = label
    for turn in history:
        show_turn(turn)
    with st.container():
        typed = st.chat_input(
            "Ask about this hiking area", max_chars=600, key=f"ask-{park}"
        )
    question = typed or suggestion
    if question:
        with st.spinner("Checking trail sources…"):
            try:
                index = get_index(
                    PAGES, PASSAGES, PARKS, (ROOT / "engine.py").read_bytes()
                )
            except (requests.RequestException, OSError, ValueError):
                st.error(
                    "The search model could not load. Try again, or browse the Source library tab."
                )
                st.stop()
            writer = (
                get_writer(str(writer_path), str(verifier_dir)) if use_writer else None
            )
            answer = index.answer(question, park, writer=writer)
        history.append((question, answer))
        st.rerun()
    if history and st.button("Clear this conversation"):
        history.clear()
        st.rerun()

with visit:
    st.markdown(
        f'<h2 class="area-heading">{html.escape(area["name"])}</h2>',
        unsafe_allow_html=True,
    )
    notes_by_id = {note["id"]: note for note in PASSAGES}
    pages_by_id = {page["id"]: page for page in PAGES}
    for label, ids in area["visit"].items():
        st.subheader(label)
        if label == "Featured hikes":
            st.caption(
                "The sources describe these routes without ranking them by traffic."
            )
        for note_id in ids:
            note = notes_by_id.get(note_id)
            if note:
                page = pages_by_id[note["source"]]
                st.markdown(note["passage"].replace("$", r"\$"))
                st.caption(
                    f"[{page['title']}]({page['url']}) · Reviewed {page['reviewed']}"
                )

with sources:
    st.markdown('<h2 class="area-heading">Source library</h2>', unsafe_allow_html=True)
    selection = [p for p in PAGES if p["park"] == park]
    passages_by_source = defaultdict(list)
    for c in PASSAGES:
        passages_by_source[c["source"]].append(c)
    st.caption(f"{area['name']} · {len(selection)} sources")
    for p in selection:
        with st.expander(p["title"]):
            for c in passages_by_source[p["id"]]:
                st.write(f"**{c['heading']}**")
                st.markdown(c["passage"].replace("$", r"\$"))
            st.markdown(f"[Read the official source]({p['url']})")
            st.caption(
                f"Reviewed {p['reviewed']}"
                + (
                    f" · Publisher date {p['published_or_updated']}"
                    if p["published_or_updated"]
                    else ""
                )
            )
