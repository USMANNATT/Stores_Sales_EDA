"""Landing page for the two planned analytics workspaces."""

import streamlit as st

# Compact spacing for this homepage only.
st.markdown(
    """
    <style>
      div[data-testid="stMainBlockContainer"] {
        padding-top: 1.25rem !important;
        padding-bottom: 1.5rem !important;
      }
      div[data-testid="stMainBlockContainer"] > div[data-testid="stVerticalBlock"] {
        gap: 0.7rem !important;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Retail Sales Analytics")
st.write("Corporación Favorita sales analytics")
st.caption("54 stores  •  33 product families  •  Historical sales, 2013–2017")

st.markdown('<hr style="margin:0.4rem 0 0.6rem;border:0;border-top:1px solid #424650;">', unsafe_allow_html=True)
st.subheader("Choose a dashboard")
st.write("Select your workspace: technical ETL + EDA analysis or historical business insights for all 54 stores.")

technical_col, business_col = st.columns(2, gap="large")

with technical_col:
    with st.container(border=True):
        st.subheader("🔬 Technical Dashboard")
        st.write("Data quality, skewness, summary statistics, missing values, and cleaning methods.")
        st.caption("Live data · Technical analysis available")
        if st.button("Open Technical Dashboard", type="primary", use_container_width=True):
            st.switch_page("app_pages/technical.py")

with business_col:
    with st.container(border=True):
        st.subheader("📈 Business Dashboard")
        st.write("Store performance, monthly and yearly sales, product families, and business insights.")
        st.caption("Store Manager · Real cleaned sales data · Admin view planned")
        if st.button("Open Business Dashboard", type="primary", use_container_width=True):
            st.switch_page("app_pages/business.py")
