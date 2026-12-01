"""Training dashboard: streamlit run src/dashboard.py."""

import streamlit as st

import analysis
import config
import data
import demo
import journal
from ui import analytics, home, logbook, planning, tools

st.set_page_config(page_title="Training | v2", page_icon="🏃", layout="wide")


@st.cache_data(ttl=config.DATA_CACHE_TTL_SECONDS, show_spinner="Loading Sheet data...")
def load_sheet(offline: bool):
    return data.load_all(offline=offline)


@st.cache_data(show_spinner="Analyzing training...")
def _build_context(tables, today, settings, plan_files):
    return analysis.build_context(tables, today, settings=settings)


def build_context(tables, today, settings):
    plan_files = tuple(
        (str(path), path.stat().st_mtime_ns, path.stat().st_size)
        for path in sorted(config.PLAN_DIR.glob("*.json"))
    )
    return _build_context(tables, today, settings, plan_files)


def build_charts(ctx, section):
    return analysis.with_charts(ctx, section)


def render():
    st.sidebar.title("TRAINING / 02")
    st.sidebar.caption("Plan deliberately. Log simply. Learn over time.")
    source = st.sidebar.selectbox(
        "Data source", ["Local journal", "Google Sheets + local", "Offline Sheet cache + local", "Demo"],
        help="Local journal works without a Sheet. Demo is synthetic and read-only.",
    )
    if source.startswith("Google") and st.sidebar.button("Refresh Sheets"):
        load_sheet.clear()
        _build_context.clear()
    try:
        if source == "Demo":
            tables = demo.demo_tables()
            settings = {}
        else:
            base = data.empty_tables() if source == "Local journal" else load_sheet(source.startswith("Offline"))
            tables = journal.overlay(base, journal.read_tables())
            settings = journal.read_settings()
        ctx = build_context(tables, str(config.today()), settings)
    except (OSError, ValueError, KeyError) as exc:
        st.error(f"Could not load training data: {exc}")
        st.info("Choose Local journal or Demo in the sidebar, or check the source CSV headers and cache.")
        st.stop()
    if source == "Demo":
        st.sidebar.info("Synthetic, read-only example data.")
    fallback = [name for name, frame in tables.items() if frame.attrs.get("load_warning")]
    if fallback:
        st.sidebar.warning(f"Using cached data for {', '.join(fallback)}. See Data & tools.")
    st.sidebar.caption(f"As of {ctx['as_of']:%d %b %Y} · {config.APP_TIMEZONE}")
    st.sidebar.caption("Local journal data stays on this server; back it up regularly.")
    view = st.sidebar.radio(
        "Navigate", ["Home", "Planner", "Journal", "Overview", "Strength", "Sprint", "Jumps",
                     "Shin & load", "Recovery", "Sleep", "Bodyweight", "KPI", "Data & tools"],
    )
    st.title(view)
    writable = source != "Demo"
    if view == "Home":
        home.render(ctx, settings)
    elif view == "Planner":
        planning.render(tables, ctx, settings, build_context, writable=writable)
    elif view == "Journal":
        logbook.render(tables, ctx, writable=writable)
    elif view == "Data & tools":
        tools.render(tables, ctx, writable=writable)
    else:
        analytics.VIEWS[view](build_charts(ctx, view))


render()
