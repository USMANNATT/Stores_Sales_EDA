"""Render the store manager interface using verified database aggregates."""
import json
from pathlib import Path

import pandas as pd
import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parent


def _records(frame, date_columns):
    data = frame.copy()
    for name, format_string in date_columns.items():
        data[name] = pd.to_datetime(data[name]).dt.strftime(format_string)
    return json.loads(data.to_json(orient="records", double_precision=15))


def render_business_dashboard(data, store):
    """Display the reference-style dashboard with real, selected-store data."""
    payload = {
        "store": {"store_nbr": int(store["store_nbr"]),
                  "city": str(store["city"]), "state": str(store["state"])},
        "detail": _records(data["detail"], {"date": "%Y-%m-%d"}),
        "monthly": _records(data["monthly"], {"month": "%Y-%m"}),
    }
    template = (ROOT / "business_dashboard_template.html").read_text(encoding="utf-8")
    script = (ROOT / "business_dashboard.js").read_text(encoding="utf-8")
    safe_json = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    markup = template.replace("__PAYLOAD__", safe_json).replace("__JAVASCRIPT__", script)
    components.html(markup, height=2300, scrolling=True)
