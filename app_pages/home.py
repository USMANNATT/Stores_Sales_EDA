"""Landing page for the two planned analytics workspaces."""

import streamlit as st

st.title("Retail Sales Analytics")
st.write("Corporación Favorita sales analytics")
st.caption("54 stores  •  33 product families  •  Historical sales, 2013–2017")

st.divider()
st.subheader("Choose a dashboard")
st.write("Select where you want to go. Both dashboards will be developed in the next phase.")

technical_col, business_col = st.columns(2, gap="large")

with technical_col:
    with st.container(border=True):
        st.subheader("🔬 Technical Dashboard")
        st.write("Data quality, skewness, summary statistics, missing values, and cleaning methods.")
        st.caption("Page created · Dashboard coming later")
        if st.button("Open Technical Dashboard", type="primary", use_container_width=True):
            st.switch_page("app_pages/technical.py")

with business_col:
    with st.container(border=True):
        st.subheader("📈 Business Dashboard")
        st.write("Store performance, monthly and yearly sales, product families, and business insights.")
        st.caption("Page created · Dashboard coming later")
        if st.button("Open Business Dashboard", type="primary", use_container_width=True):
            st.switch_page("app_pages/business.py")
