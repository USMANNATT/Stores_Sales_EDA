"""Full-width standalone HTML report view.

Nothing here loads data or displays the Streamlit loading screen. The HTML is
already prepared by app_pages/manager.py. This page contains ONE report.
"""
import streamlit as st

st.markdown("""
<style>
/* Let the report occupy the viewport rather than a narrow Streamlit column. */
[data-testid="stAppViewContainer"],
[data-testid="stHeader"] {background:#05060a!important}
[data-testid="stHeader"] {height:0!important;min-height:0!important;visibility:hidden!important}
[data-testid="stMainBlockContainer"] {
  max-width:none!important;width:100%!important;
  padding:0!important;margin:0!important;
}
[data-testid="stMain"] {width:100%;padding:0!important}
div[data-testid="stVerticalBlock"]{gap:0!important}
[data-testid="stElementContainer"]{width:100%!important;margin:0!important}
iframe{display:block;width:100%!important;border:0!important}
</style>
""", unsafe_allow_html=True)

report = st.session_state.get("prepared_store_report")
selected = st.session_state.get("business_store")
prepared = st.session_state.get("prepared_store_id")
if not report or prepared != selected:
    st.info("Open the Business Dashboard, choose a store, and prepare its report first.")
    if st.button("← Select a Store", type="primary"):
        st.session_state.business_view = "manager"
        st.switch_page("app_pages/business.py")
    st.stop()

# The existing Codex design is a complete HTML document. This is the
# report's own full-width page, not a second dashboard below a loader.
# Streamlit's auto-height iframe makes the outer browser page scroll;
# it does not introduce an independent fixed-height scroll panel.
st.iframe(report, width="stretch", height="content")
