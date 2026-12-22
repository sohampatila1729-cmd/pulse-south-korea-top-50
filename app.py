"""PULSE · Run with python -m streamlit run app.py."""
import streamlit as st
from pulse.dashboard import ROOT, SOURCE_FILES, Selection, load_data, select
from pulse.ui import header, html
from pulse import views

st.set_page_config(page_title="PULSE · South Korea Top 50", page_icon="🎧", layout="wide",
                   initial_sidebar_state="expanded")
st.html(ROOT / "pulse/theme.css")

PAGES = {
    "Overview": ("space_dashboard", "Chart overview", "How often tracks return to the Top 50 and how long they stay."),
    "Chart explorer": ("graphic_eq", "Chart explorer", "Follow one track across its entries, exits and returns."),
    "Comebacks": ("replay", "Comebacks", "Compare time outside the chart with the strength of each return."),
    "Momentum": ("monitoring", "Momentum & retention", "Compare first observations with confirmed returns over time."),
    "Content": ("album", "Release characteristics", "Explore how release format, length and explicit content relate to momentum."),
    "Fandom": ("groups", "Fandom intensity", "Compare chart behavior across tracks and artist credits."),
    "Data & methods": ("fact_check", "Data & methods", "Full-source audit, scoring rules and study limitations."),
}


@st.cache_data(show_spinner=False)
def cached_data(stamps):
    return load_data()


if not all(path.is_file() for path in SOURCE_FILES):
    st.error("Missing data. Restore the processed tables or run python -m pulse.audit and python -m pulse.pipeline.")
    st.stop()
events, daily, audit = cached_data(tuple(p.stat().st_mtime_ns for p in SOURCE_FILES))
low, high = daily.date.min().date(), daily.date.max().date()
labels = {r.track_id: f"{r.song} · {r.artist}" for r in events.drop_duplicates("track_id").itertuples()}


def reset():
    for k in ["dates", "artists", "tracks", "minimum", "release", "content", "gap_limit"]:
        st.session_state.pop(k, None)


with st.sidebar:
    bars = "".join(f'<i style="height:{n}px"></i>' for n in [8, 19, 29, 14, 21])
    html(f'<div class="brand"><div class="mark">{bars}</div><strong>PULSE</strong></div>')
    html('<div class="kicker">Workspace</div>')
    page = st.radio("Navigation", list(PAGES), key="nav", label_visibility="collapsed", width="stretch",
                    format_func=lambda p: f":material/{PAGES[p][0]}: {p}")
    if page != "Data & methods":
        html('<div class="line"></div><div class="kicker">Filters</div>')
        dates = st.date_input("Date range", (low, high), min_value=low, max_value=high,
                              format="DD/MM/YYYY", key="dates")
        artists = st.multiselect("Artist credit", sorted(events.artist.unique(), key=str.casefold),
                                 placeholder="All artists", key="artists")
        tracks = st.multiselect("Song", sorted(labels, key=lambda t: labels[t].casefold()),
                                format_func=labels.get, placeholder="All songs", key="tracks")
        release = st.segmented_control("Release type", ["All", "Single", "Album"], default="All",
                                       required=True, key="release", width="stretch")
        minimum = st.slider("Minimum re-entries", 0, int(events[events.kind=="reentry"].track_id.value_counts().max()),
                            0, key="minimum")
        content = st.selectbox("Content", ["All", "Clean", "Explicit"], key="content")
        st.button("Reset filters", icon=":material/restart_alt:", on_click=reset, width="stretch")
        st.caption("Dates select run starts. Chart explorer shows daily positions. Release labels come from the start of each run.")
    html('<div class="line"></div><div class="note">Historical playlist snapshots<br>South Korea · 2024–2025</div>')

# Scroll only when changing sections. Filters should not move the reader.
if st.session_state.get("last_section") != page:
    st.session_state.last_section = page
    st.html(f"""<script data-view="{list(PAGES).index(page)}">
        document.querySelector('[data-testid="stMain"]')?.scrollTo(0, 0);
    </script>""", unsafe_allow_javascript=True)

if page == "Data & methods":
    header(*PAGES[page][1:], low, high)
    views.quality(audit)
    st.stop()
if len(dates) != 2:
    st.info("Select both the start and end dates to update the charts.")
    st.stop()
start, end = dates
header(*PAGES[page][1:], start, end)
starts, shown = select(events, daily, start, end, artists, tracks, release, content, minimum)
if shown.empty:
    st.info("No chart positions match these filters. Try widening the dates or lowering the re-entry minimum.")
    st.button("Clear filters", on_click=reset)
    st.stop()
s = Selection(starts, shown)
if page == "Chart explorer":
    views.explorer(s, labels, audit, start, end)
elif page == "Overview":
    views.overview(s, start, end, audit)
elif not s.r and page != "Momentum":
    st.info("No confirmed returns in this selection. Try a longer period, or view daily positions in Chart explorer.")
elif page == "Comebacks":
    views.comebacks(s)
elif page == "Momentum":
    views.momentum(s)
elif page == "Content":
    views.content(s)
elif page == "Fandom":
    views.fandom(s)
st.caption("PULSE   /   South Korea Top 50     ·     Historical data     ·     Scores describe chart behavior only.")
