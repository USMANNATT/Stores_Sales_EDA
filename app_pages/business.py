"""Store manager dashboard backed by the cleaned retail sales dataset."""
import os
from pathlib import Path

import psycopg
import streamlit as st
from dotenv import load_dotenv

from business_data import list_stores, load_manager_data
from business_dashboard import render_business_dashboard

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env.local")
load_dotenv(ROOT / ".env")

st.markdown("""
<style>
[data-testid="stAppViewContainer"], [data-testid="stHeader"] {background:#000;color:#f2f2f7}
[data-testid="stMainBlockContainer"] {max-width:1260px;padding-top:1rem}
</style>
""", unsafe_allow_html=True)

if st.button("← Back to Home"):
    st.switch_page("app_pages/home.py")

st.title("Business Dashboard")
st.caption("Explore recorded sales by store, family and date.")
url = os.getenv("DATABASE_URL")
if not url:
    try:
        url = st.secrets.get("DATABASE_URL")
    except (FileNotFoundError, KeyError):
        url = None
if not url:
    st.info("The dataset connection has not been configured yet.")
    st.stop()


@st.cache_data(ttl=3600, show_spinner="Loading stores…")
def cached_stores(database_url):
    return list_stores(database_url)


@st.cache_data(ttl=3600, show_spinner="Loading recorded store data…")
def cached_manager_data(database_url, store_nbr):
    return load_manager_data(database_url, store_nbr)


if "business_view" not in st.session_state:
    st.session_state.business_view = None
if "business_store" not in st.session_state:
    st.session_state.business_store = None

if st.session_state.business_view is None:
    st.subheader("Choose a view")
    manager_column, admin_column = st.columns(2)
    if manager_column.button("Store manager", use_container_width=True):
        st.session_state.business_view = "manager"
        st.rerun()
    if admin_column.button("Admin", use_container_width=True):
        st.session_state.business_view = "admin"
        st.rerun()
    st.stop()

if st.button("← Change view"):
    st.session_state.business_view = None
    st.session_state.business_store = None
    st.rerun()

if st.session_state.business_view == "admin":
    st.subheader("Admin dashboard")
    st.info("The admin dashboard will be added in a later phase.")
    st.stop()

try:
    stores = cached_stores(url)
except (psycopg.Error, ValueError):
    st.error("Store information is unavailable. Please check the dataset connection.")
    st.stop()
if stores.empty:
    st.info("There are no stores available in the dataset yet.")
    st.stop()

st.caption("Store selection is a navigation choice and does not provide account authentication.")
store_options = stores.to_dict("records")
store_labels = {int(s["store_nbr"]): f"Store {s['store_nbr']} · {s['city']}, {s['state']}" for s in store_options}
if st.session_state.business_store is None:
    selected_store = st.selectbox("Select your store", list(store_labels), index=None,
                                  placeholder="Choose a store", format_func=store_labels.get)
    if st.button("Open dashboard", disabled=selected_store is None):
        st.session_state.business_store = selected_store
        st.rerun()
    st.stop()

if st.button("← Change store"):
    st.session_state.business_store = None
    st.rerun()
store_number = st.session_state.business_store
store = next(s for s in store_options if int(s["store_nbr"]) == store_number)
try:
    manager_data = cached_manager_data(url, store_number)
except (psycopg.Error, ValueError):
    st.error("This store's sales data could not be loaded. Please try again.")
    st.stop()
render_business_dashboard(manager_data, store)
