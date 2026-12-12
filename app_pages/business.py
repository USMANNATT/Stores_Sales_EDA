"""Select an Admin or Store Manager view; render Codex's real-data dashboard.

A public university project demonstration, not account authentication.
This file is intentionally independent of app_pages/technical.py.
"""
import os
from pathlib import Path

import psycopg
import streamlit as st
from dotenv import load_dotenv

from business_data import list_stores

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
.biz-step {background:#0c101a;border:1px solid #293847;border-radius:15px;padding:18px 20px;
  line-height:1.65;margin:11px 0 20px;color:#c2cedd;}
.biz-step strong {color:#f4f9fd;}
.biz-step-num {color:#22d3ee;font:750 .8rem ui-monospace,monospace;letter-spacing:.12em;}
.biz-selected {background:linear-gradient(105deg,#101e2b,#131325);border:1px solid #326275;
 border-radius:16px;padding:20px 22px;margin:17px 0;}
.biz-selected h3 {margin:5px 0;color:#f2f8fb;font-size:1.4rem;}
.biz-selected p {margin:3px 0;color:#a9b8cb;}

</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=3600, show_spinner="Loading available stores…")
def cached_stores(database_url):
    return list_stores(database_url)




if "business_view" not in st.session_state:
    st.session_state.business_view = None
if "business_store" not in st.session_state:
    st.session_state.business_store = None

header_cols = st.columns([1, 3])
with header_cols[0]:
    if st.button("← Main Homepage", key="business_home", use_container_width=True):
        st.session_state.business_view = None
        st.session_state.business_store = None
        st.session_state.pop("business_store_meta", None)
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
store_numbers = sorted(int(item["store_nbr"]) for item in store_options)

st.markdown("### Select your store")
st.markdown(
    '<div class="biz-step"><div class="biz-step-num">STORE MANAGER · 54 STORES</div>'
    '<div>Choose your <strong>store number</strong> from the list. '
    'Then select <strong>Open Store Dashboard</strong> to view its '
    'historical sales and business insights on the next page.</div></div>',
    unsafe_allow_html=True,
)

chosen = st.selectbox(
    "Store number",
    options=store_numbers,
    index=None,
    format_func=lambda number: f"Store {number}",
    placeholder="Select a store (1–54)",
    key="business_store_picker",
)

if chosen is not None:
    st.markdown(
        f'<div class="biz-selected"><div class="biz-step-num">SELECTED STORE</div>'
        f'<h3>🏬 Store {chosen}</h3>'
        '<p>Ready to open historical sales analysis, 2013–2017.</p></div>',
        unsafe_allow_html=True,
    )

if st.button(
    "Open Store Dashboard →", key="open_selected_store",
    type="primary", disabled=chosen is None, use_container_width=True,
):
    selected = next(item for item in store_options if int(item["store_nbr"]) == chosen)
    st.session_state.business_store = int(chosen)
    st.session_state.business_store_meta = selected
    st.switch_page("app_pages/manager.py")

st.caption("Historical university demonstration; store selection does not require an account.")
