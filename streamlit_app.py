"""Streamlit entry point: homepage and future dashboard navigation."""

import streamlit as st

st.set_page_config(
    page_title="Retail Sales Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

home = st.Page("app_pages/home.py", title="Home", default=True)
technical = st.Page(
    "app_pages/technical.py",
    title="Technical Dashboard",
    url_path="technical",
)
business = st.Page(
    "app_pages/business.py",
    title="Business Dashboard",
    url_path="business",
)
manager = st.Page(
    "app_pages/manager.py",
    title="Store Manager Dashboard",
    url_path="store-manager",
)
report = st.Page(
    "app_pages/store_report.py",
    title="Store Sales Report",
    url_path="store-report",
)

# Navigation is displayed as two large choices on the home page.
# Both destination pages also work via their direct links.
page = st.navigation([home, technical, business, manager, report], position="hidden")
page.run()
