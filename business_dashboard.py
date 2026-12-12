"""Render Codex's store manager design with a compressed, self-contained payload.

The historical data can contain tens of thousands of family-day records per
store. Sending raw JSON into one Streamlit HTML component can overwhelm the
WebSocket/browser. Compress the exact prepared records; decompress client-side.
"""
import base64
import gzip
import json
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent


def _frame_json(frame, date_columns):
    """Serialize numeric sales and nullable flags without building Python dict rows."""
    export = frame.copy()
    for name, date_format in date_columns.items():
        export[name] = pd.to_datetime(export[name]).dt.strftime(date_format)
    return export.to_json(orient="records", double_precision=15, force_ascii=False)


def build_business_dashboard_html(data, store):
    """Build the complete HTML report without rendering it on the loading page."""
    identity = json.dumps(
        {"store_nbr": int(store["store_nbr"]),
         "city": str(store["city"]), "state": str(store["state"])},
        ensure_ascii=False, separators=(",", ":"),
    )
    details = _frame_json(data["detail"], {"date": "%Y-%m-%d"})
    peers = _frame_json(data["monthly"], {"month": "%Y-%m"})
    payload = '{"store":' + identity + ',"detail":' + details + ',"monthly":' + peers + ',"forecast":' + (ROOT / "forecast.json").read_text() + '}'
    # Compression normally removes >90% of redundant JSON keys and repeated
    # family-day flags. The underlying records are NOT approximated or sampled.
    compressed = gzip.compress(payload.encode("utf-8"), compresslevel=6, mtime=0)
    encoded = base64.b64encode(compressed).decode("ascii")
    template = (ROOT / "business_dashboard_template.html").read_text(encoding="utf-8")
    script = (ROOT / "business_dashboard.js").read_text(encoding="utf-8")
    if "__COMPRESSED_PAYLOAD__" not in template or "__JAVASCRIPT__" not in template:
        raise ValueError("Business Dashboard template is missing its payload placeholders.")
    panel = (ROOT / "forecast_panel.html").read_text(encoding="utf-8")
    template = template.replace('<main id="dash">', panel + '<main id="dash">')
    ui = (ROOT / "forecast_ui.js").read_text(encoding="utf-8")
    script = (ROOT / "forecast.js").read_text(encoding="utf-8") + script.replace("__FORECAST_UI__", ui)
    markup = template.replace("__COMPRESSED_PAYLOAD__", encoded).replace("__JAVASCRIPT__", script)
    return markup


def render_business_dashboard(data, store):
    """Backward-compatible render helper for the report-only page."""
    markup = build_business_dashboard_html(data, store)
    st.iframe(markup, width="stretch", height="content")
