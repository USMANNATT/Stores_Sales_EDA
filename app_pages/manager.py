"""Historical Store Manager data-preparation page.

This is intentionally ONLY a loading and confirmation screen. The actual
dashboard has its own route, app_pages/store_report.py, with no duplicate title
or Streamlit dashboard controls.
"""
import os
from pathlib import Path

import psycopg
import streamlit as st
from dotenv import load_dotenv

from business_data import list_stores, load_store_detail, load_monthly_benchmarks
from business_dashboard import build_business_dashboard_html

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env.local")
load_dotenv(ROOT / ".env")

st.markdown("""
<style>
[data-testid="stAppViewContainer"],[data-testid="stHeader"]{background:#05060a;color:#f2f2f7}
[data-testid="stMainBlockContainer"]{max-width:960px;padding-top:1.4rem;padding-bottom:3rem}
.loader-kicker{font:700 .76rem ui-monospace,monospace;color:#22d3ee;letter-spacing:.16em;margin:24px 0 9px}
.loader-title{font-size:clamp(2rem,4vw,2.95rem);font-weight:800;letter-spacing:-.04em;
 background:linear-gradient(90deg,#fff,#22d3ee 70%,#a78bfa);
 -webkit-background-clip:text;background-clip:text;color:transparent}
.loader-caption{color:#aebccc;line-height:1.7;margin:8px 0 23px}
.loader-panel{background:#0c121c;border:1px solid #28394b;border-radius:18px;padding:22px;margin:13px 0 20px}
.loader-ready{background:#0e271f;border:1px solid #2c695a;border-radius:14px;
 padding:17px;color:#b9ecd5;margin:18px 0}
[data-testid="stProgress"]{background:#0d1522;border:1px solid #304252;border-radius:14px;
 padding:15px 17px;margin:11px 0}
[data-testid="stProgress"] [role="progressbar"]{height:11px;border-radius:999px}
[data-testid="stProgress"] [role="progressbar"] > div{
 background:linear-gradient(95deg,#22d3ee,#a78bfa,#34d399)!important;
 background-size:180% 100%!important;animation:loader-shimmer 2s linear infinite}
@keyframes loader-shimmer{from{background-position:0%}to{background-position:180%}}
@media(prefers-reduced-motion:reduce){[data-testid="stProgress"] [role="progressbar"] > div{animation:none}}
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
    st.session_state.pop("prepared_store_report", None)
    st.session_state.pop("prepared_store_id", None)
    st.switch_page("app_pages/business.py")


if st.button("← Change Store"):
    back_to_selection()

store_number = st.session_state.get("business_store")
store_number = int(store_number) if store_number is not None else None
if store_number is None or not 1 <= store_number <= 54:
    st.info("Select a store from the Business Dashboard first.")
    if st.button("Choose a Store →", type="primary"):
        back_to_selection()
    st.stop()

st.markdown('<div class="loader-kicker">STORE MANAGER · HISTORICAL DATA</div>',
            unsafe_allow_html=True)
st.markdown(f'<div class="loader-title">Preparing Store {store_number}</div>',
            unsafe_allow_html=True)
st.markdown(
    '<div class="loader-caption">Preparing the actual sales records and real-store '
    'comparisons for your university project demonstration. '
    'The finished HTML report will open on the next page only when you choose to view it.</div>',
    unsafe_allow_html=True,
)

database_url = os.getenv("DATABASE_URL")
if not database_url:
    try:
        database_url = st.secrets.get("DATABASE_URL")
    except (FileNotFoundError, KeyError):
        database_url = None
if not database_url:
    st.error("The historical sales database is not configured.")
    st.stop()

try:
    if st.session_state.get("prepared_store_id") != store_number or not st.session_state.get("prepared_store_report"):
        store = st.session_state.get("business_store_meta")
        if not isinstance(store, dict) or int(store.get("store_nbr", -1)) != store_number:
            stores = cached_stores(database_url)
            rows = stores.loc[stores["store_nbr"] == store_number].to_dict("records")
            if not rows:
                raise ValueError("The store does not exist in the dataset.")
            store = rows[0]
            st.session_state.business_store_meta = store

        st.markdown('<div class="loader-panel">', unsafe_allow_html=True)
        progress = st.progress(0, text="1 / 3 · Preparing Store Manager data")
        detail = cached_store_detail(database_url, store_number)
        progress.progress(45, text="1 / 3 · Store records ready")
        st.caption(f"✓ {len(detail):,} historical product-family sales records")

        progress.progress(50, text="2 / 3 · Preparing store comparisons")
        monthly = cached_monthly_benchmarks(database_url)
        progress.progress(85, text="2 / 3 · Recorded store comparisons ready")

        progress.progress(90, text="3 / 3 · Preparing the separate HTML report")
        prepared = build_business_dashboard_html({"detail": detail, "monthly": monthly}, store)
        st.session_state.prepared_store_report = prepared
        st.session_state.prepared_store_id = store_number
        progress.progress(100, text="Ready · HTML dashboard prepared")
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown(
        '<div class="loader-ready">✓ Your dashboard is ready. '
        'Open it on a separate page with no loading steps or duplicate headings.</div>',
        unsafe_allow_html=True,
    )
    if st.button("Open Dashboard →", key="open_prepared_report",
                 type="primary", use_container_width=True):
        st.switch_page("app_pages/store_report.py")

except (psycopg.Error, ValueError, KeyError, TypeError, OSError) as error:
    st.error("Could not prepare the historical dashboard.")
    code = (f" · PostgreSQL code: {error.sqlstate}"
            if isinstance(error, psycopg.Error) and error.sqlstate else "")
    st.caption(f"Diagnostic: {type(error).__name__}{code}. See Manage app → Logs.")
    if st.button("↻ Retry", type="primary"):
        cached_store_detail.clear()
        cached_monthly_benchmarks.clear()
        st.session_state.pop("prepared_store_report", None)
        st.rerun()
