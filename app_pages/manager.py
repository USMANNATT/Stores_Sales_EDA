"""Store Manager dashboard on its own URL (/store-manager).

The Business page is only a view/store selector. This page displays Codex's
existing HTML + JS dashboard for a selected, actual store.
"""
import os
from html import escape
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
[data-testid="stMainBlockContainer"] {max-width: 1300px;padding-top: 1.15rem;}
.manager-kicker {color:#22d3ee;font:750 .76rem ui-monospace,monospace;letter-spacing:.15em;margin:4px 0 7px;}
.manager-title {font-size:clamp(1.65rem,3.2vw,2.65rem);line-height:1.2;
  font-weight:780;letter-spacing:-.035em;color:#f5f8ff;}
.manager-sub {font-size:.94rem;color:#abb9c9;margin:7px 0 21px;line-height:1.7;}
/* Native progress bar stays dark and adds motion while queries run. */
div[data-testid="stProgress"] {background:#111823;border:1px solid #2b4050;
  border-radius:15px;padding:15px 17px;margin:10px 0 20px;}
div[data-testid="stProgress"] [role="progressbar"] {height:12px;border-radius:999px;}
div[data-testid="stProgress"] [role="progressbar"] > div {
  background:linear-gradient(95deg,#22d3ee,#a78bfa,#34d399) !important;
  background-size:180% 100% !important;animation:manager-shimmer 2s linear infinite;}
@keyframes manager-shimmer {
  from {background-position:0% 50%;}to {background-position:180% 50%;}
}
@media(prefers-reduced-motion:reduce) {
  div[data-testid="stProgress"] [role="progressbar"] > div {animation:none;}
}
</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=3600, show_spinner=False, max_entries=4)
def cached_store_detail(database_url, store_number):
    return load_store_detail(database_url, store_number)


@st.cache_data(ttl=21600, show_spinner=False, max_entries=1)
def cached_monthly_benchmarks(database_url):
    return load_monthly_benchmarks(database_url)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_stores(database_url):
    return list_stores(database_url)


def back_to_selection():
    st.session_state.business_view = "manager"
    st.session_state.business_store = None
    st.session_state.pop("business_store_meta", None)
    st.switch_page("app_pages/business.py")


store_number = st.session_state.get("business_store")
store_number = int(store_number) if store_number is not None else None

buttons = st.columns([1.1, 1.25, 3])
with buttons[0]:
    if st.button("← Change Store", use_container_width=True):
        back_to_selection()
with buttons[1]:
    if st.button("← Business Views", use_container_width=True):
        st.session_state.business_store = None
        st.session_state.business_view = None
        st.session_state.pop("business_store_meta", None)
        st.switch_page("app_pages/business.py")

if store_number is None or not 1 <= store_number <= 54:
    st.info("Choose a store from the Business Dashboard selection page before opening this view.")
    if st.button("Choose a Store →", type="primary"):
        back_to_selection()
    st.stop()

database_url = os.getenv("DATABASE_URL")
if not database_url:
    try:
        database_url = st.secrets.get("DATABASE_URL")
    except (FileNotFoundError, KeyError):
        database_url = None
if not database_url:
    st.error("The historical sales database is not configured.")
    st.stop()

# Reuse the real location chosen on the prior page. Verify in SQL if this
# page was opened without having visited the selector in this session.
store = st.session_state.get("business_store_meta")
if not isinstance(store, dict) or int(store.get("store_nbr", -1)) != store_number:
    try:
        stores = cached_stores(database_url)
        matches = stores.loc[stores["store_nbr"] == store_number].to_dict("records")
        if not matches:
            raise ValueError("The selected store is not in the dataset.")
        store = matches[0]
        st.session_state.business_store_meta = store
    except (psycopg.Error, ValueError, KeyError, TypeError) as error:
        st.error("Could not verify the selected store.")
        st.caption(f"Diagnostic: {type(error).__name__}")
        st.stop()

st.markdown('<div class="manager-kicker">STORE MANAGER · HISTORICAL BUSINESS INTELLIGENCE</div>',
            unsafe_allow_html=True)
st.markdown(
    f'<div class="manager-title">Store {store_number} · '
    f'{escape(str(store["city"]))}</div>', unsafe_allow_html=True
)
st.markdown(
    f'<div class="manager-sub">{escape(str(store["state"]))}, Ecuador · '
    'Historical sales from 2013 to August 2017 · Values are units sold, not revenue or profit.'
    '</div>', unsafe_allow_html=True
)

progress_area = st.empty()
detail_area = st.empty()
try:
    with progress_area.container():
        progress = st.progress(0, text="STEP 1 OF 3 · Preparing selected store records")
        status = st.empty()
        status.caption("Reading actual sales and cleaned store-day information…")
        detail = cached_store_detail(database_url, store_number)
        progress.progress(45, text="STEP 1 OF 3 COMPLETE · Store records verified")
        status.caption(f"✓ {len(detail):,} real product-family records prepared.")

        progress.progress(50, text="STEP 2 OF 3 · Preparing city and state comparisons")
        monthly = cached_monthly_benchmarks(database_url)
        progress.progress(85, text="STEP 2 OF 3 COMPLETE · Actual store comparisons available")
        status.caption("✓ Store, city, state and chain comparison data prepared.")

        progress.progress(92, text="STEP 3 OF 3 · Building interactive dashboard")
        # The renderer produces the existing Codex HTML/JS view, with a
        # compressed, lossless payload for the selected store.
        progress.progress(100, text="READY · Preparing the interactive sales charts")
        status.caption("✓ Dataset verified; opening dashboard.")
    # Render OUTSIDE the progress placeholder: removing the completed progress
    # must not remove the HTML chart component.
    render_business_dashboard({"detail": detail, "monthly": monthly}, store)
    progress_area.empty()
except (psycopg.Error, ValueError, KeyError, TypeError, OSError) as error:
    progress_area.empty()
    st.error("The selected store dashboard could not be prepared.")
    code = (f" · PostgreSQL code: {error.sqlstate}" if isinstance(error, psycopg.Error)
            and error.sqlstate else "")
    st.caption(f"Diagnostic: {type(error).__name__}{code}. See Manage app → Logs for details.")
    if st.button("↻ Retry Loading", type="primary"):
        cached_store_detail.clear()
        cached_monthly_benchmarks.clear()
        st.rerun()
    st.stop()
