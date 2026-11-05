"""Select an Admin or Store Manager view; render Codex's real-data dashboard.

A public university project demonstration, not account authentication.
This file is intentionally independent of app_pages/technical.py.
"""
import os
from pathlib import Path

import psycopg
import streamlit as st
from dotenv import load_dotenv

from business_data import list_stores, load_store_detail, load_monthly_benchmarks
from business_dashboard import render_business_dashboard

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env.local")
load_dotenv(ROOT / ".env")

st.markdown("""
<style>
[data-testid="stAppViewContainer"], [data-testid="stHeader"] {
    background: #05060a; color: #f2f2f7;
}
[data-testid="stMainBlockContainer"] {
    max-width: 1280px; padding-top: 1.2rem;
}
.biz-overline {
    font: 700 .75rem ui-monospace,monospace; letter-spacing: .17em;
    color: #22d3ee; margin: 12px 0 4px;
}
.biz-heading {
    font-size: clamp(2rem,3.9vw,3.1rem); font-weight: 780;
    line-height: 1.17; letter-spacing: -.045em; padding: 2px 0 9px;
    background: linear-gradient(95deg,#fff 10%,#22d3ee 70%,#a78bfa);
    -webkit-background-clip: text; background-clip: text; color: transparent;
}
.biz-sub {color: #9ba7b8; line-height: 1.7; margin-bottom: 20px;}
.biz-choice {
    padding: 23px 23px 13px; background: #0c0e16;
    border: 1px solid #263241; border-radius: 18px; min-height: 169px;
}
.biz-choice-title {font-size: 1.38rem; font-weight: 740; color: #f5f7fc; margin-bottom: 7px;}
.biz-choice-sub {color: #a5b3c5; font-size: .96rem; line-height: 1.6;}
.biz-note {padding: 13px 16px; background: #101923; border-left: 3px solid #22d3ee;
           border-radius: 0 10px 10px 0; color: #bac7d6; margin: 17px 0;}
</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=3600, show_spinner="Loading available stores…")
def cached_stores(database_url):
    return list_stores(database_url)


@st.cache_data(ttl=3600, show_spinner=False, max_entries=4)
def cached_store_detail(database_url, store_number):
    return load_store_detail(database_url, store_number)


@st.cache_data(ttl=21600, show_spinner=False, max_entries=1)
def cached_monthly_benchmarks(database_url):
    # Shared by every store: do not repeat an all-store aggregate on each click.
    return load_monthly_benchmarks(database_url)


if "business_view" not in st.session_state:
    st.session_state.business_view = None
if "business_store" not in st.session_state:
    st.session_state.business_store = None

header_cols = st.columns([1, 3])
with header_cols[0]:
    if st.button("← Main Homepage", key="business_home", use_container_width=True):
        st.switch_page("app_pages/home.py")

st.markdown('<div class="biz-overline">CORPORACIÓN FAVORITA · HISTORICAL SALES</div>', unsafe_allow_html=True)
st.markdown('<div class="biz-heading">Business Intelligence</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="biz-sub">Explore historical sales across Ecuador’s 54 stores '
    'and 33 product families. All displayed sales values represent units sold, '
    'not revenue or profit.</div>', unsafe_allow_html=True,
)

if st.session_state.business_view is None:
    st.markdown("### Choose your workspace")
    manager_col, admin_col = st.columns(2, gap="large")
    with manager_col:
        st.markdown(
            '<div class="biz-choice"><div class="biz-choice-title">🏬 Store Manager</div>'
            '<div class="biz-choice-sub">Choose any store and explore its recorded '
            'daily sales, monthly performance, product-family calendar, '
            'and comparisons with actual nearby stores.</div></div>',
            unsafe_allow_html=True,
        )
        if st.button("Open Store Manager View", key="open_store_manager",
                     type="primary", use_container_width=True):
            st.session_state.business_view = "manager"
            st.rerun()
    with admin_col:
        st.markdown(
            '<div class="biz-choice"><div class="biz-choice-title">📊 Admin</div>'
            '<div class="biz-choice-sub">Chain-wide management workspace for comparing '
            'all stores and regions. This is reserved for a later project phase; '
            'no admin figures are simulated.</div></div>',
            unsafe_allow_html=True,
        )
        if st.button("Open Admin View", key="open_admin", use_container_width=True):
            st.session_state.business_view = "admin"
            st.rerun()
    st.markdown(
        '<div class="biz-note">Academic demonstration · Historical data (2013–2017). '
        'View selection is not a login or access-control system.</div>',
        unsafe_allow_html=True,
    )
    st.stop()

nav_cols = st.columns([1, 1, 3])
with nav_cols[0]:
    if st.button("← Change View", use_container_width=True):
        st.session_state.business_view = None
        st.session_state.business_store = None
        st.rerun()

if st.session_state.business_view == "admin":
    st.subheader("Admin Dashboard")
    st.info("The admin view is planned for a later stage. Store Manager is ready for demonstration.")
    st.stop()

database_url = os.getenv("DATABASE_URL")
if not database_url:
    try:
        database_url = st.secrets.get("DATABASE_URL")
    except (FileNotFoundError, KeyError):
        database_url = None
if not database_url:
    st.error("The historical sales dataset connection is not configured.")
    st.stop()

try:
    stores = cached_stores(database_url)
except (psycopg.Error, ValueError, KeyError, TypeError) as error:
    st.error("Could not read the 54 stores from Neon.")
    st.caption(f"Diagnostic: {type(error).__name__}"
               + (f" · PostgreSQL code: {error.sqlstate}" if isinstance(error, psycopg.Error) and error.sqlstate else ""))
    st.stop()
if stores.empty:
    st.warning("No stores are available in the historical sales dataset.")
    st.stop()

store_options = stores.to_dict("records")
store_labels = {
    int(s["store_nbr"]): f"Store {s['store_nbr']} · {s['city']}, {s['state']}"
    for s in store_options
}
if st.session_state.business_store not in store_labels:
    st.session_state.business_store = None

if st.session_state.business_store is None:
    st.markdown("### Select one store")
    st.caption(f"{len(store_labels)} stores available. City and state come from the actual dataset.")
    chosen = st.selectbox(
        "Store number and location", options=sorted(store_labels),
        index=None, format_func=store_labels.get,
        placeholder="Choose a store, e.g. Store 44 · Quito",
        key="business_store_picker",
    )
    if chosen is not None:
        matched = next(s for s in store_options if int(s["store_nbr"]) == chosen)
        st.markdown(
            f'<div class="biz-note">Selected <b>Store {chosen}</b> in '
            f'<b>{matched["city"]}, {matched["state"]}</b>. '
            'The dashboard will use this store’s historical sales records.</div>',
            unsafe_allow_html=True,
        )
    if st.button("Open Store Dashboard →", key="open_selected_store",
                 type="primary", disabled=chosen is None):
        st.session_state.business_store = int(chosen)
        st.rerun()
    st.stop()

with nav_cols[1]:
    if st.button("← Change Store", key="business_change_store", use_container_width=True):
        st.session_state.business_store = None
        st.rerun()

store_number = int(st.session_state.business_store)
store = next(s for s in store_options if int(s["store_nbr"]) == store_number)
st.caption(f'Store {store_number} · {store["city"]}, {store["state"]} · '
           'Cleaned sales data, 2013 to August 2017')

try:
    with st.status("Preparing your historical Store Manager dashboard…",
                   expanded=True, state="running") as progress:
        st.write("1 / 2 · Reading this store's recorded sales and prepared store-day data")
        detail = cached_store_detail(database_url, store_number)
        st.write(f"✓ {len(detail):,} product-family sales records found.")
        st.write("2 / 2 · Loading comparisons for real stores in the same city and state")
        monthly = cached_monthly_benchmarks(database_url)
        st.write("✓ Historical peer benchmarks are ready.")
        progress.update(label="Historical sales dashboard ready",
                        state="complete", expanded=False)
except (psycopg.Error, ValueError, KeyError, TypeError) as error:
    st.error("The store's historical dataset could not be loaded.")
    st.caption(f"Diagnostic: {type(error).__name__}"
               + (f" · PostgreSQL code: {error.sqlstate}"
                  if isinstance(error, psycopg.Error) and error.sqlstate else "")
               + ". See Manage app → Logs for full details.")
    if st.button("↻ Try loading again", key="retry_business", type="primary"):
        st.cache_data.clear()
        st.rerun()
    st.stop()

render_business_dashboard({"detail": detail, "monthly": monthly}, store)
