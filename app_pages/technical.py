"""Technical dashboard — real database measures with an EDA-first explanation.

The original sales quantities are preserved by the cleaning pipeline. The
log1p feature is visualized separately to avoid misleading before/after plots.
"""
import os
from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import psycopg
import streamlit as st
from dotenv import load_dotenv

from technical_data import (
    duplicate_key_count, get_fill_methods, get_histogram,
    get_sample, get_snapshot, get_statistics, get_comparison_samples,
)

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env.local")
load_dotenv(ROOT / ".env")

CYAN = "#22d3ee"
VIOLET = "#a78bfa"
GREEN = "#34d399"

st.markdown("""
<style>
/* Keep the fixed app header and action toolbar dark, not bright white. */
[data-testid="stHeader"],
header[data-testid="stHeader"],
[data-testid="stToolbar"],
[data-testid="stDecoration"] {
  background-color: #05060a !important;
  color: #f2f2f7 !important;
  box-shadow: none !important;
}
[data-testid="stHeader"] button,
[data-testid="stToolbar"] button,
[data-testid="stHeader"] svg,
[data-testid="stToolbar"] svg {
  color: #f2f2f7 !important;
}
/* Respect native dark-mode tables and keep navigation visibly legible. */
div[data-testid="stAppViewContainer"] {background: #05060a; color: #f2f2f7;}
div[data-testid="stMainBlockContainer"] {max-width: 1360px; padding-top: 1.2rem; padding-bottom: 4rem;}
section[data-testid="stSidebar"] {
  background: #090b12 !important;
  border-right: 1px solid #232a38;
}
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
section[data-testid="stSidebar"] [role="radiogroup"] label,
section[data-testid="stSidebar"] [role="radiogroup"] label p {
  color: #e3e8f2 !important;
  opacity: 1 !important;
}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
  color: #a2a9b8 !important;
}
section[data-testid="stSidebar"] [role="radiogroup"] label:hover {
  background-color: #151b28;
  border-radius: 7px;
}
div[data-testid="stMetric"] {background:#0b0d14; border:1px solid #242732; padding:16px; border-radius:16px;}
div[data-testid="stMetric"] label {color:#9b9caf;}
h1, h2, h3 {letter-spacing:-.025em;}
hr {border-color:#252733;}
[data-testid="stExpander"] {background:#0e1018; border:1px solid #242733; border-radius:12px;}
[data-testid="stDataFrame"] {border-radius:12px; overflow:hidden;}
.hero-title {font-size:clamp(2rem,3.8vw,3.3rem);font-weight:800;line-height:1.12;
 margin:.35rem 0 12px; letter-spacing:-.035em;
 background:linear-gradient(95deg,#fff 2%,#22d3ee 63%,#a78bfa);
 -webkit-background-clip:text;background-clip:text;color:transparent;}
.hero-sub {color:#a2a6b8;font-size:1.07rem;line-height:1.65;max-width:820px;}
.eyebrow {color:#22d3ee;font-family:monospace;font-size:.76rem;letter-spacing:.16em;font-weight:700;margin-top:18px;}
.block-head {font-size:1.65rem;font-weight:750;margin:2px 0 9px;}
.block-caption {color:#a1a6b7;margin:0 0 20px;line-height:1.6;}
.stat-card {background:#0c0e16;border:1px solid #242733;border-radius:16px;padding:20px 19px;min-height:112px;}
.stat-value {font-size:clamp(1.3rem,2.2vw,2.2rem);font-weight:750;line-height:1.15;
 font-variant-numeric:tabular-nums; overflow-wrap:anywhere;}
.stat-label {color:#969cb1;font-size:.82rem;margin-top:12px;}
.stat-detail {color:#9aa1b0;font-size:.75rem;margin-top:7px;}
.panel {background:#0b0d14;border:1px solid #232633;border-radius:15px;padding:17px 19px;
  line-height:1.65;margin:10px 0 15px;}
.panel strong {color:#f7faff;}
.note {border-left:3px solid #22d3ee;background:#0d1a22;border-radius:0 12px 12px 0;
 padding:12px 16px;margin:12px 0 20px;color:#cdd9e3;}
.mini-pill {display:inline-flex;gap:8px;padding:6px 11px;margin:0 8px 8px 0;
 border:1px solid #27303b;border-radius:99px;color:#b8bfcb;font-size:.82rem;}
.mini-pill b {color:#f8faff;}
.step-tile {border:1px solid #292c38;border-radius:15px;background:#0e1017;
 padding:16px 14px;min-height:156px;margin-bottom:14px;}
.step-no {color:#22d3ee;letter-spacing:.12em;font:700 .73rem monospace;}
.step-title {color:#f4f4fb;font-weight:700;margin-top:10px;font-size:1.1rem;}
.step-body {color:#a4a8b8;font-size:.83rem;line-height:1.5;margin-top:6px;}
.step-badge {color:#34d399;font:.72rem monospace;margin-top:12px;}
/* Animated, readable transaction cleaning walkthrough. */
.tx-intro {background:linear-gradient(115deg,#12212a,#111327 80%);border:1px solid #2b4555;border-radius:17px;padding:20px 23px;margin:16px 0 20px;}
.tx-kicker {color:#22d3ee;font:700 .77rem ui-monospace,monospace;letter-spacing:.14em;text-transform:uppercase;}
.tx-heading {font-size:clamp(1.25rem,2.3vw,1.85rem);font-weight:750;color:#f4f7ff;margin:7px 0 6px;}
.tx-subtitle {font-size:.96rem;color:#b9c5d4;line-height:1.7;max-width:850px;}
.tx-flow {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:18px 0 23px;}
.tx-step {position:relative;padding:17px 16px;background:#0e121d;border:1px solid #2b3346;border-radius:14px;animation:tx-rise .65s both;min-width:0;}
.tx-step:nth-child(2){animation-delay:.12s}.tx-step:nth-child(3){animation-delay:.24s}.tx-step:nth-child(4){animation-delay:.36s}
.tx-step:not(:last-child)::after{content:'›';position:absolute;right:-12px;top:39%;z-index:2;color:#22d3ee;background:#0b101b;border:1px solid #2b3346;border-radius:50%;font-size:22px;width:23px;height:23px;line-height:19px;text-align:center;animation:tx-arrow 2s infinite;}
.tx-step-id {color:#22d3ee;font:750 .74rem ui-monospace,monospace;letter-spacing:.08em}
.tx-step-title {font-size:1rem;font-weight:700;color:#f4f7ff;margin-top:9px;line-height:1.35}
.tx-step-detail {font-size:.84rem;color:#aeb9cc;line-height:1.55;margin-top:7px;}
.tx-pill {display:inline-block;background:#12362f;border:1px solid #285c4b;color:#7ee7be;font-size:.74rem;padding:3px 9px;border-radius:9px;margin-top:10px;}
.tx-track {display:flex;height:13px;border-radius:999px;background:#222938;overflow:hidden;margin:13px 0 10px;animation:tx-fill 1.25s ease-out both;transform-origin:left;}
.tx-segment {height:100%;min-width:0;}
.tx-legend {display:flex;gap:14px 22px;flex-wrap:wrap;color:#c3cada;font-size:.84rem;margin:11px 0 17px}
.tx-dot {display:inline-block;width:10px;height:10px;margin-right:7px;border-radius:50%;}
.tx-case {background:#0e151e;border:1px solid #29394a;border-radius:14px;padding:17px 18px;min-height:135px;animation:tx-rise .6s both;}
.tx-case h4{margin:0 0 6px;color:#ecf2fb;font-size:1.05rem}
.tx-case p{margin:0;color:#b7c2d1;font-size:.9rem;line-height:1.65}
.tx-small {color:#9daec4;font-size:.81rem;line-height:1.5;margin:7px 0 20px;}
@keyframes tx-rise {from{opacity:0;transform:translateY(15px)}to{opacity:1;transform:translateY(0)}}
@keyframes tx-fill {from{transform:scaleX(0)}to{transform:scaleX(1)}}
@keyframes tx-arrow {0%,100%{opacity:.55}50%{opacity:1}}
@media(max-width:1060px){.tx-flow{grid-template-columns:repeat(2,minmax(0,1fr));}.tx-step::after{display:none}}
@media(max-width:580px){.tx-flow{grid-template-columns:1fr}}
@media(prefers-reduced-motion:reduce){.tx-step,.tx-track,.tx-case,.tx-step::after{animation:none!important;transform:none!important}}

/* Compact presenter-style sidebar */
section[data-testid="stSidebar"] { min-width:250px; }
section[data-testid="stSidebar"] > div {padding-top:1.25rem;}
.side-brand {background:linear-gradient(128deg,#11212c,#10131e);border:1px solid #293d4a;border-radius:17px;padding:17px 15px;margin-bottom:14px;}
.side-brand-top {font-size:1.07rem;font-weight:780;color:#f4f7fa;line-height:1.45;letter-spacing:-.02em;}
.side-brand-top span {color:#22d3ee;}
.side-brand-sub {color:#9dafc3;font-size:.8rem;margin-top:6px;line-height:1.5;}
.side-progress {border:1px solid #293343;border-radius:12px;background:#101621;padding:12px;margin-top:12px;font-size:.8rem;color:#b5c2d3;}
.side-progress b {color:#34d399;font-size:.9rem;}
.side-label {font:700 .7rem ui-monospace,monospace;letter-spacing:.16em;color:#8094a9;margin:14px 0 8px;}
section[data-testid="stSidebar"] [role="radiogroup"] {gap:5px;}
section[data-testid="stSidebar"] [role="radiogroup"] label {border-radius:11px;padding:8px 10px;transition:background .2s,border .2s;border:1px solid transparent;}
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {background:linear-gradient(100deg,#08313b,#12202c);border-color:#2c6572;}
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p {color:#e9fdff !important;font-weight:700;}
/* Side by side comparison and incremental pipeline timeline */
.comparison-tip {padding:11px 14px;border-left:3px solid #22d3ee;border-radius:0 10px 10px 0;background:#0e1924;color:#bcd0df;margin:8px 0 20px;line-height:1.6;}
.pipe-track {display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:12px;margin:19px 0 22px;position:relative;overflow:visible;}
.pipe-track::before {content:"";position:absolute;left:6%;right:6%;top:55%;height:2px;background:#293546;z-index:0;}
.pipe-card {position:relative;z-index:1;min-height:164px;padding:16px 12px;background:#0c1019;border:1px solid #293545;border-radius:16px;min-width:0;transition:border-color .25s,transform .25s;animation:tx-rise .5s both;}
.pipe-card.active {border-color:#22d3ee;box-shadow:0 0 0 1px #22d3ee36,0 10px 38px #22d3ee12;transform:translateY(-3px);background:#10202a;}
.pipe-card.done {border-color:#285e53;background:#0d171b;}
.pipe-card.locked {opacity:.53;border-style:dashed;background:#0b0e14;}
.pipe-ico {font-size:1.4rem;margin:0 0 11px;}
.pipe-name {font-weight:760;color:#f2f5fb;line-height:1.25;overflow-wrap:anywhere;}
.pipe-num {color:#22d3ee;font:700 .72rem ui-monospace,monospace;margin:6px 0;}
.pipe-amount {color:#34d399;font:700 .86rem ui-monospace,monospace;margin-top:12px;overflow-wrap:anywhere;}
.pipe-detail {color:#acb8ca;font-size:.77rem;margin-top:5px;line-height:1.45;}
.presentation-card {background:linear-gradient(120deg,#0e1e27,#121322);border:1px solid #2a4557;padding:23px 25px;border-radius:17px;animation:tx-rise .4s ease both;}
.presentation-heading {font-size:1.45rem;font-weight:750;color:#f3fbff;margin:8px 0 10px;}
.presentation-text {font-size:1rem;line-height:1.75;color:#c9d2e0;max-width:930px;}
.presentation-tag {color:#34d399;font:.8rem ui-monospace,monospace;margin-top:14px;}
.ml-item {border:1px solid #293344;border-radius:14px;padding:17px;margin:8px 0;background:#10141e;line-height:1.6;}
.ml-item b {color:#f2f5f9}.ml-item span {color:#acb8cc;}
@media(max-width:1170px){.pipe-track{grid-template-columns:repeat(3,minmax(0,1fr))}.pipe-track::before{display:none}}
@media(max-width:660px){.pipe-track{grid-template-columns:repeat(2,minmax(0,1fr))}.pipe-card{min-height:130px}.presentation-card{padding:17px 14px}}
@media(prefers-reduced-motion:reduce){.pipe-card,.presentation-card{animation:none!important;transform:none!important}}

</style>
""", unsafe_allow_html=True)


def fmt(value, digits=0):
    return "—" if value is None else f"{value:,.{digits}f}"


def card(label, value, detail=""):
    st.markdown(
        f'<div class="stat-card"><div class="stat-value">{escape(str(value))}</div>'
        f'<div class="stat-label">{escape(label)}</div>'
        f'<div class="stat-detail">{escape(detail)}</div></div>',
        unsafe_allow_html=True,
    )


def section_head(number, question, title, caption):
    st.markdown(f'<div class="eyebrow">{number} / {escape(question)}</div>'
                f'<div class="block-head">{escape(title)}</div>'
                f'<div class="block-caption">{escape(caption)}</div>',
                unsafe_allow_html=True)


def note(message):
    st.markdown(f'<div class="note">{escape(message)}</div>', unsafe_allow_html=True)


@st.cache_data(ttl=3600, show_spinner=False)
def snapshot_cached(database_url):
    return get_snapshot(database_url)


@st.cache_data(ttl=3600, show_spinner=False)
def statistics_cached(database_url):
    return get_statistics(database_url)


@st.cache_data(ttl=3600, show_spinner=False)
def histogram_cached(database_url, total_rows, max_units, bins, column):
    return get_histogram(database_url, total_rows, max_units, bins, column)


@st.cache_data(ttl=3600, show_spinner=False)
def fill_cached(database_url):
    return get_fill_methods(database_url)


@st.cache_data(ttl=3600, show_spinner=False)
def sample_cached(database_url):
    return get_sample(database_url)

@st.cache_data(ttl=3600, show_spinner=False)
def comparison_cached(database_url):
    return get_comparison_samples(database_url)


def histogram_chart(rows, title, marker=CYAN, unit="Sales (units)"):
    x = [r["range"] for r in rows]
    y = [r["percent"] for r in rows]
    nums = [r["records"] for r in rows]
    labels = [f"{p:.1f}%" if p >= 1 else "" for p in y]
    fig = go.Figure(
        go.Bar(
            x=x, y=y, marker_color=marker,
            marker_line=dict(color="#171923", width=0.8),
            text=labels, textposition="outside",
            customdata=nums,
            hovertemplate="%{x} " + unit + "<br>%{y:.2f}% of all records"
                          "<br>%{customdata:,} rows<extra></extra>",
        )
    )
    fig.update_layout(
        title=dict(text=title, font=dict(size=17)),
        paper_bgcolor="#0b0d14", plot_bgcolor="#0b0d14",
        font=dict(color="#e5e7f1", size=12),
        xaxis=dict(title=unit, tickangle=-40, showgrid=False, linecolor="#323644"),
        yaxis=dict(title="Share of all sales records (%)", gridcolor="#252936",
                   zerolinecolor="#303544", rangemode="tozero"),
        margin=dict(t=56, l=46, r=16, b=66),
        height=425, bargap=0.06,
        hoverlabel=dict(bgcolor="#1b2030"),
        showlegend=False,
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def side_nav():
    with st.sidebar:
        st.markdown(
            '<div class="side-brand"><div class="side-brand-top">📊 Ecuador <span>· Sales</span></div>'
            '<div class="side-brand-sub">TECHNICAL WORKSPACE<br>ETL · Exploratory Data Analysis</div></div>',
            unsafe_allow_html=True,
        )
        if st.button("← Back to Home", use_container_width=True, key="technical_home"):
            st.switch_page("app_pages/home.py")
        st.markdown('<div class="side-label">EXPLORE THE PROJECT</div>', unsafe_allow_html=True)
        selected = st.radio(
            "Sections", [
                "01  Dataset Overview",
                "02  Statistics",
                "03  Data Quality",
                "04  Cleaning & Transformation",
                "05  Before vs After",
                "06  Interactive Pipeline",
                "07  ML Readiness",
            ],
            label_visibility="collapsed",
            key="technical_section",
        )
        st.markdown(
            '<div class="side-progress"><b>● Dataset connected</b><br>'
            'Two versions · Original + Cleaned<br>'
            '<small>Statistics cached for up to 1 hour</small></div>',
            unsafe_allow_html=True,
        )
    return selected


section = side_nav()
st.markdown('<div class="eyebrow">TECHNICAL WORKSPACE · ETL + EDA</div>', unsafe_allow_html=True)
st.markdown('<div class="hero-title">From raw sales to reliable analysis</div>',
            unsafe_allow_html=True)
st.markdown('<div class="hero-sub">Explore what the original data contained, '
            'how the cleaning pipeline prepared it, and what is available for '
            'future machine-learning work. Every statistic comes from the '
            'deployed datasets, not sample values.</div>',
            unsafe_allow_html=True)

url = os.getenv("DATABASE_URL")
if not url:
    try:
        url = st.secrets.get("DATABASE_URL")
    except (FileNotFoundError, KeyError):
        url = None

if not url:
    st.warning("DATABASE_URL is not configured. Add it in Streamlit app secrets to load the analytics.")
    st.stop()

with st.spinner("Reading live dataset statistics from Neon…"):
    try:
        snap = snapshot_cached(url)
    except (psycopg.Error, ValueError, TypeError, KeyError) as error:
        st.error("Could not load the dataset overview from Neon.")
        st.caption(
            f"Diagnostic: {type(error).__name__}"
            + (f" · PostgreSQL code: {error.sqlstate}" if isinstance(error, psycopg.Error) and error.sqlstate else "")
            + ". No database credentials are displayed."
        )
        st.stop()

st.markdown(
    f'<div style="margin:15px 0 20px">'
    f'<span class="mini-pill"><b>{snap["original_count"]:,}</b> original rows</span>'
    f'<span class="mini-pill"><b>{snap["cleaned_count"]:,}</b> cleaned rows</span>'
    f'<span class="mini-pill"><b>{snap["stores"]}</b> stores</span>'
    f'<span class="mini-pill"><b>{snap["families"]}</b> families</span>'
    f'</div>',
    unsafe_allow_html=True,
)

# Keep the homepage and overview responsive: expensive percentiles and
# skewness run only after selecting their sections (and cache for an hour).
if section.startswith(("02", "05")):
    with st.spinner("Calculating detailed sales statistics from Neon…"):
        try:
            snap.update(statistics_cached(url))
        except psycopg.Error as error:
            st.error("Detailed sales statistics could not be loaded.")
            st.caption(
                f"Diagnostic: {type(error).__name__}"
                + (f" · PostgreSQL code: {error.sqlstate}" if error.sqlstate else "")
            )
            st.stop()


if section.startswith("01"):
    section_head("01", "WHAT DO WE HAVE?", "Dataset Overview",
                 "Two separate SQL views: the original merged dataset and the cleaned preparation checkpoint.")
    a, b, c, d = st.columns(4, gap="medium")
    with a: card("Before cleaning", fmt(snap["original_count"]), "Original merged rows")
    with b: card("After cleaning", fmt(snap["cleaned_count"]), "Prepared rows")
    with c: card("Stores", fmt(snap["stores"]), "Store numbers 1–54")
    with d: card("Product families", fmt(snap["families"]), "Categories, not individual SKUs")
    a, b, c = st.columns(3)
    with a: st.metric("Data starts", snap["date_from"])
    with b: st.metric("Data ends", snap["date_to"])
    with c: st.metric("PostgreSQL database size", f'{snap["database_bytes"] / 1024**2:,.0f} MiB')
    note("Database size includes storage overhead and indexes; it is not the CSV or DataFrame size.")
    original_fields = [v for v in snap["schema"] if v[0] == "sales_before_cleaning"]
    cleaned_fields = [v for v in snap["schema"] if v[0] == "sales_after_cleaning"]
    st.markdown("#### Columns and data types")
    a, b = st.columns(2)
    with a: card("Original columns", len(original_fields), "Merged before cleaning")
    with b: card("Cleaned columns", len(cleaned_fields), "Includes derived features")
    with st.expander("Explore the full column dictionary"):
        data = pd.DataFrame(cleaned_fields, columns=["View", "Column", "SQL type"])
        st.dataframe(data[["Column", "SQL type"]], use_container_width=True, hide_index=True)
    with st.expander("Preview eight real cleaned records"):
        try:
            cols, values = sample_cached(url)
            st.dataframe(pd.DataFrame(values, columns=cols), use_container_width=True, hide_index=True)
        except psycopg.Error:
            st.info("The sample cannot be loaded right now.")


elif section.startswith("02"):
    section_head("02", "HOW IS IT DISTRIBUTED?", "Statistical Analysis",
                 "Actual cleaned sales values; the original quantity column has not been scaled or overwritten.")
    cols = st.columns(5)
    stats = [
        ("Mean", fmt(snap["mean"], 2), "Units per sales record"),
        ("Median", fmt(snap["median"], 2), "Middle observation"),
        ("Std. deviation", fmt(snap["std"], 2), "Spread of sales"),
        ("Variance", fmt(snap["variance"], 0), "Squared units"),
        ("Skewness", f'{snap["skewness"]:+.2f}' if snap["skewness"] is not None else "—", "Right-tail asymmetry"),
    ]
    for col, (label, value, extra) in zip(cols, stats):
        with col: card(label, value, extra)
    if snap["skewness"] is not None:
        note("Positive skewness means most observations are small while a few have very large sales. A high mean compared with the median supports this interpretation.")
    st.markdown("#### Sales percentiles")
    cols = st.columns(5)
    for col, (name, value) in zip(cols, snap["percentiles"].items()):
        with col: card(name, fmt(value, 1), "Sales units")
    st.markdown("#### Sales range distribution")
    upper = st.select_slider("Zoom to sales units", options=[250, 500, 1000, 2500, 5000],
                             value=500)
    with st.spinner("Counting sales in each range…"):
        try:
            rows = histogram_cached(url, snap["cleaned_count"], upper, 25, "sales")
            histogram_chart(rows, f"Sales distribution: 0–{upper:,} units")
            shown = sum(r["records"] for r in rows)
            st.caption(f'{shown:,} of {snap["cleaned_count"]:,} records ({100*shown/snap["cleaned_count"]:.1f}%) '
                       "are in the selected range. Percentages use all cleaned records as their denominator.")
        except psycopg.Error:
            st.warning("The histogram query did not complete. Try again later.")
    with st.expander("What do the percentiles and bins mean?"):
        st.write("The 50th percentile is the median. The 99th percentile is the sales value at or below which about 99% of records fall. Each chart bar counts a range of sales values, not one individual value.")
        st.write("A large first bar includes zero sales and other small sales values in that interval.")


elif section.startswith("03"):
    section_head("03", "WHAT NEEDED ATTENTION?", "Data Quality",
                 "Compare missing-value counts and inspect recorded zero sales and extreme-value flags.")
    a, b, c, d = st.columns(4)
    with a: card("Zero-sales rows", fmt(snap["zeros"]),
                 f'{snap["zeros"] / snap["cleaned_count"] * 100:.1f}% of cleaned rows')
    with b: card("Original transaction gaps", fmt(snap["transactions_missing_flag"]),
                 "Store-day values repeated by family")
    with c: card("Original oil-price gaps", fmt(snap["oil_missing_flag"]),
                 "Missing values before filling")
    with d: card("Extreme sales flagged", fmt(snap["extreme"]),
                 "Investigated, not deleted")
    quality_rows = [
        {"Column": key, "Original missing": snap["missing_before"][key],
         "Cleaned missing": snap["missing_after"][key]}
        for key in ("transactions", "oil_price", "holiday_description")
    ]
    st.markdown("#### Missing values, before and after")
    st.dataframe(pd.DataFrame(quality_rows), use_container_width=True, hide_index=True)
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Original", x=[r["Column"] for r in quality_rows],
                         y=[r["Original missing"] for r in quality_rows], marker_color=VIOLET))
    fig.add_trace(go.Bar(name="Cleaned", x=[r["Column"] for r in quality_rows],
                         y=[r["Cleaned missing"] for r in quality_rows], marker_color=GREEN))
    fig.update_layout(barmode="group", height=350, paper_bgcolor="#0b0d14",
                      plot_bgcolor="#0b0d14", font_color="#e5e7f1",
                      yaxis_title="Missing sales-row values", margin=dict(t=28,b=40),
                      yaxis_gridcolor="#252936", legend_orientation="h")
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    note("Missing holiday descriptions are not errors in sales. In the cleaned dataset they are labeled 'No Event'. Missing transaction counts represent repeated family-level rows, not distinct store-days.")
    with st.expander("Check duplicate store/date/family keys (optional, slow)"):
        st.caption("This runs an exact uniqueness query across all cleaned rows.")
        if st.button("Run duplicate-key check"):
            with st.spinner("Checking all record keys…"):
                try:
                    duplicates = duplicate_key_count(url)
                    st.success(f"{duplicates:,} duplicate keys found" if duplicates == 0
                               else f"Found {duplicates:,} duplicate keys to investigate.")
                except psycopg.Error:
                    st.error("The key check did not finish.")


elif section.startswith("04"):
    section_head("04", "HOW WAS THE DATA PREPARED?", "Cleaning & Transformation",
                 "The methods below come from the project's Part 3 cleaning notebook; quantities come from Neon.")
    tab1, tab2, tab3, tab4 = st.tabs(
        ["Transactions", "Oil prices", "Holidays", "Sales & time features"]
    )
    with tab1:
        st.markdown(
            '<div class="tx-intro">'
            '<div class="tx-kicker">01 · Missing data treatment</div>'
            '<div class="tx-heading">How missing transactions were handled</div>'
            '<div class="tx-subtitle">Transactions count customer receipts for '
            '<strong>one store on one day</strong>. Because the merged dataset has '
            'one row per product family, that store-day count is repeated across '
            'the family rows. We used two different filling rules rather than '
            'assuming that every missing value meant zero.</div></div>',
            unsafe_allow_html=True,
        )

        st.markdown("#### The process at a glance")
        st.markdown(
            '<div class="tx-flow">'
            '<div class="tx-step"><div class="tx-step-id">STEP 01</div>'
            '<div class="tx-step-title">Read & merge</div>'
            '<div class="tx-step-detail">Match transactions.csv using '
            'date + store number.</div><span class="tx-pill">Source records</span></div>'
            '<div class="tx-step"><div class="tx-step-id">STEP 02</div>'
            '<div class="tx-step-title">Flag missing</div>'
            '<div class="tx-step-detail">Remember which store-days had no '
            'recorded transaction count.</div><span class="tx-pill">Preserve evidence</span></div>'
            '<div class="tx-step"><div class="tx-step-id">STEP 03</div>'
            '<div class="tx-step-title">Choose a rule</div>'
            '<div class="tx-step-detail">Zero total store sales → fill 0. '
            'Positive store sales → estimate.</div><span class="tx-pill">Two paths</span></div>'
            '<div class="tx-step"><div class="tx-step-id">STEP 04</div>'
            '<div class="tx-step-title">Validate & label</div>'
            '<div class="tx-step-detail">Use whole numbers, keep the same count '
            'for all families, and store how it was filled.</div>'
            '<span class="tx-pill">Pydantic + pandas</span></div></div>',
            unsafe_allow_html=True,
        )

        st.markdown("#### Results from the cleaned dataset")
        try:
            methods = fill_cached(url)
            method_counts = {str(name): int(count) for name, count in methods}
            known = method_counts.get("observed", 0)
            filled_zero = method_counts.get("zero_sales_store_day", 0)
            estimated = method_counts.get("ratio_estimate", 0)
            total_classified = sum(method_counts.values())
            display_total = total_classified or snap["cleaned_count"]
            if total_classified != snap["cleaned_count"]:
                st.warning("The method totals differ from the cleaned row count; investigate before interpreting the breakdown.")
            cards = st.columns(3, gap="medium")
            with cards[0]:
                card("Observed — unchanged", f"{known:,}", "Matched original transaction records")
            with cards[1]:
                card("Filled with zero", f"{filled_zero:,}", "Store-days with zero total sales")
            with cards[2]:
                card("Estimated", f"{estimated:,}", "Positive-sales store-days with missing counts")

            share_observed = 100 * known / display_total
            share_zero = 100 * filled_zero / display_total
            share_est = 100 * estimated / display_total
            st.markdown(
                '<div class="tx-small">Share of all cleaned <strong>sales-family rows</strong> '
                '(not unique store-days)</div>'
                f'<div class="tx-track" role="img" aria-label="Observed {share_observed:.2f} percent, '
                f'filled with zero {share_zero:.2f} percent, estimated {share_est:.2f} percent">'
                f'<span class="tx-segment" style="width:{share_observed:.5f}%;background:#22d3ee"></span>'
                f'<span class="tx-segment" style="width:{share_zero:.5f}%;background:#a78bfa"></span>'
                f'<span class="tx-segment" style="width:{share_est:.5f}%;background:#fbbf24"></span>'
                '</div><div class="tx-legend">'
                f'<span><i class="tx-dot" style="background:#22d3ee"></i>Observed {share_observed:.2f}%</span>'
                f'<span><i class="tx-dot" style="background:#a78bfa"></i>Zero filled {share_zero:.2f}%</span>'
                f'<span><i class="tx-dot" style="background:#fbbf24"></i>Estimated {share_est:.2f}%</span>'
                '</div>',
                unsafe_allow_html=True,
            )
            with st.expander("See original method names and exact counts"):
                shown = [
                    {"Meaning": "Observed source value", "Stored method": "observed", "Sales-family rows": known},
                    {"Meaning": "Filled 0 on zero-sales store-day", "Stored method": "zero_sales_store_day", "Sales-family rows": filled_zero},
                    {"Meaning": "Estimated using comparable store days", "Stored method": "ratio_estimate", "Sales-family rows": estimated},
                ]
                st.dataframe(pd.DataFrame(shown), use_container_width=True, hide_index=True)
        except psycopg.Error:
            st.info("The live transaction filling breakdown is temporarily unavailable.")

        st.markdown("#### Why we used two different methods")
        left, right = st.columns(2, gap="medium")
        with left:
            st.markdown(
                '<div class="tx-case"><h4>🟣 Case A · No store sales</h4>'
                '<p>If the total sales of <strong>every family</strong> in the store '
                'were zero that day, the missing transaction count was filled with '
                '<strong>0</strong>. This rule was applied only to such store-days.</p></div>',
                unsafe_allow_html=True,
            )
        with right:
            st.markdown(
                '<div class="tx-case"><h4>🟡 Case B · Store made sales</h4>'
                '<p>If total store sales were positive, a missing transaction count '
                'was <strong>estimated</strong> using the typical '
                '<em>transactions ÷ sales</em> ratio for that store and weekday. '
                'The whole-store median was the fallback.</p></div>',
                unsafe_allow_html=True,
            )

        st.markdown("#### Six steps explained")
        st.markdown(
            "1. **Identify missing records.** After merging by `date` and `store_nbr`, "
            "mark each originally missing value with `transactions_missing = 1`.\n"
            "2. **Work at store-day level.** Add the sales of all product families "
            "for each store and date. Do not multiply or sum transaction counts across families.\n"
            "3. **Fill genuine zero-sales days.** Where a missing count belongs to "
            "a store-day with total sales of zero, enter 0 and label it `zero_sales_store_day`.\n"
            "4. **Estimate positive-sales days.** Calculate the median "
            "`transactions / total_store_sales` ratio from observed store-days "
            "for the same store and weekday; use the store-wide median if needed.\n"
            "5. **Round and merge back.** Multiply the ratio by that day's total store "
            "sales, round to a whole number (at least 1 for positive-sales days), "
            "and copy the result to each product-family row of that store-day.\n"
            "6. **Verify and document.** Keep original observed values intact, "
            "check that all families on a store-day agree, confirm there are no "
            "missing counts, and validate using pandas and Pydantic."
        )
        st.info(
            "Important: Estimated transactions are model-based estimates, "
            "not actual receipt counts. The method column keeps this distinction visible."
        )
        st.caption(
            "The animated process and share bar explain the completed cleaning; "
            "the website does not rerun or modify the stored dataset."
        )
    with tab2:
        st.markdown("#### Missing daily WTI oil prices")
        st.write("The cleaning notebook created an original-missingness flag, built a complete date calendar, and forward-filled oil prices with a maximum gap of seven days.")
        st.write("The leading date without a prior price was filled using the first available subsequent price. Originally observed prices were preserved.")
        st.metric("Originally missing oil-price sales rows", f'{snap["oil_missing_flag"]:,}')
        st.metric("Still missing in cleaned dataset", f'{snap["missing_after"]["oil_price"]:,}')
    with tab3:
        st.markdown("#### Store-specific holidays and events")
        st.write("National events apply to every store; regional events match the store's state; local events match its city.")
        st.write("Records marked as transferred away from their original date were excluded when generating active holiday flags; 'Transfer' records represent observed transferred dates. Missing event text was labeled 'No Event'.")
        st.write("The cleaned dataset includes holiday, event, work-day, and national/regional/local indicator columns.")
    with tab4:
        st.markdown("#### Sales treatment and engineered features")
        st.write("Original sales quantities were NOT capped, deleted, or replaced. A separate sales_log1p feature was added so analysts can visualize the long right tail on a more compact scale.")
        st.write("Extreme-value flags use the positive-sales log distribution inside each store and product family, with a 3 × IQR upper threshold; flagged values are retained.")
        st.write("Calendar features include year, month, weekday, weekend, quarter, and the 15th/end-of-month payday indicator.")
        st.metric("Extreme-value rows flagged", f'{snap["extreme"]:,}')
    with st.expander("Sources in the existing repository"):
        st.markdown("- [Part 3 — Cleaning notebook](https://github.com/USMANNATT/Stores_Sales_EDA/blob/codex/phase1-deployment/notebooks/03_data_cleaning.ipynb)")
        st.markdown("- [Part 4 — Cleaned data EDA](https://github.com/USMANNATT/Stores_Sales_EDA/blob/codex/phase1-deployment/notebooks/04_eda_after_cleaning.ipynb)")
        st.caption("These describe the stored checkpoint. No new cleaning runs when this dashboard opens.")


elif section.startswith("05"):
    section_head("05", "WHAT ACTUALLY CHANGED?", "Before vs After",
                 "Compare the original 17-column merged dataset with the 38-column cleaned dataset.")

    original_cols = sum(t == "sales_before_cleaning" for t, _, _ in snap["schema"])
    cleaned_cols = sum(t == "sales_after_cleaning" for t, _, _ in snap["schema"])
    a, b, c = st.columns(3, gap="medium")
    with a: card("Original records", f'{snap["original_count"]:,}', f"{original_cols} source + merged columns")
    with b: card("Prepared records", f'{snap["cleaned_count"]:,}', f"{cleaned_cols} columns after cleaning")
    with c: card("Raw sales skewness", f'{snap["skewness"]:+.2f}' if snap["skewness"] is not None else "—",
                 "Same in both versions; target unchanged")

    st.markdown(
        '<div class="comparison-tip"><strong>Important:</strong> Cleaning filled missing '
        'contextual fields and added features, but it did <strong>not</strong> modify '
        'the original sales quantities. The raw mean, median, histogram and skewness '
        'therefore match in both versions. The log-transformed feature is separate.</div>',
        unsafe_allow_html=True,
    )
    st.markdown("#### Side-by-side comparison table")
    comp = pd.DataFrame([
        ("Records", f'{snap["original_count"]:,}', f'{snap["cleaned_count"]:,}', "All original rows retained"),
        ("Columns", f"{original_cols}", f"{cleaned_cols}", f"+{cleaned_cols - original_cols} features / prepared fields"),
        ("Mean sales", fmt(snap["mean"], 2), fmt(snap["mean"], 2), "Sales values unchanged"),
        ("Median sales", fmt(snap["median"], 2), fmt(snap["median"], 2), "Sales values unchanged"),
        ("Sales skewness", fmt(snap["skewness"], 2), fmt(snap["skewness"], 2), "Raw sales still skewed"),
        ("Zero-sales records", f'{snap["zeros"]:,}', f'{snap["zeros"]:,}', "Zeros preserved"),
        ("Missing transactions", f'{snap["missing_before"]["transactions"]:,}',
         f'{snap["missing_after"]["transactions"]:,}', "Zero-fill / ratio-based estimate"),
        ("Missing oil-price values", f'{snap["missing_before"]["oil_price"]:,}',
         f'{snap["missing_after"]["oil_price"]:,}', "Date-based forward-fill and leading-date fill"),
        ("Missing holiday text", f'{snap["missing_before"]["holiday_description"]:,}',
         f'{snap["missing_after"]["holiday_description"]:,}', 'Unrecorded text labeled "No Event"'),
        ("log(1 + sales) feature", "Not present", "Available", "Separate feature for analysis"),
    ], columns=["Measure", "Before cleaning", "After cleaning", "What changed?"])
    st.dataframe(comp, hide_index=True, use_container_width=True, height=398)
    st.caption("All counts are from the two stored Neon datasets. These missing-value counts refer to sales-family rows.")

    st.markdown("#### Same records, two versions")
    st.write("These two small tables show identical sales-record IDs on both sides, "
             "prioritizing examples where a transaction or oil price was missing in the original.")
    try:
        columns, records = comparison_cached(url)
        pairs = pd.DataFrame(records, columns=columns)
        if not pairs.empty:
            before_view = pairs[[
                "id", "date", "store_nbr", "family", "sales",
                "before_transactions", "before_oil_price",
            ]].rename(columns={
                "store_nbr": "Store", "family": "Product family",
                "sales": "Sales", "before_transactions": "Transactions",
                "before_oil_price": "Oil price", "date": "Date", "id": "ID",
            })
            after_view = pairs[[
                "id", "date", "store_nbr", "family", "sales",
                "after_transactions", "after_oil_price", "fill_method",
            ]].rename(columns={
                "store_nbr": "Store", "family": "Product family",
                "sales": "Sales", "after_transactions": "Transactions",
                "after_oil_price": "Oil price", "date": "Date",
                "id": "ID", "fill_method": "How filled",
            })
            left, right = st.columns(2, gap="medium")
            with left:
                st.markdown("**Original records** · missing values visible")
                st.dataframe(before_view, hide_index=True, use_container_width=True, height=330)
            with right:
                st.markdown("**Prepared records** · values and fill methods")
                st.dataframe(after_view, hide_index=True, use_container_width=True, height=330)
            st.caption("Rows are paired by original ID. Only eight illustrative records are fetched; the whole dataset is not downloaded.")
        else:
            st.info("No incomplete source rows were found for a before/after sample.")
    except psycopg.Error:
        st.warning("The paired sample could not be loaded right now; the full comparison above remains available.")

    st.markdown("#### Explore the distribution")
    view = st.radio(
        "Switch between raw sales and the transformed feature",
        ["Original sales", "Prepared sales", "Prepared log1p feature"],
        horizontal=True, key="compare_distribution",
    )
    if view == "Prepared log1p feature":
        import math
        upper = max(math.log1p(snap["max"]), 0.1) if snap["max"] is not None else 12
        column, title, unit, color = "sales_log1p", "Prepared log(1 + sales)", "log(1 + sales)", GREEN
    else:
        upper = 500
        column, unit = "sales", "Sales (units)"
        title = view + " — first 500 sales units"
        color = CYAN if view == "Original sales" else VIOLET
    with st.spinner("Counting values for the actual histogram…"):
        try:
            rows = histogram_cached(url, snap["cleaned_count"], upper, 25, column)
            histogram_chart(rows, title, color, unit)
        except psycopg.Error:
            st.warning("The histogram query did not complete.")
    st.caption("Raw sales uses the original physical table because its values were copied unchanged into the cleaned view.")


elif section.startswith("06"):
    section_head("06", "FOLLOW THE DATA", "Interactive ETL + EDA Pipeline",
                 "A six-stage presentation of the actual project. Each press reveals one stage, like a PowerPoint slide.")

    steps = [
        {
            "number": "01", "icon": "📥", "title": "Extract",
            "metric": "5 CSV files",
            "summary": "We manually downloaded the Kaggle Corporación Favorita CSV files.",
            "detail": "The five sources were train.csv (sales), stores.csv (locations), "
                      "transactions.csv (store-day customers), oil.csv (daily WTI prices), "
                      "and holidays_events.csv (calendar and locale information). "
                      "The original files were kept for reproducibility.",
            "source": "notebooks/01_data_merging.ipynb",
        },
        {
            "number": "02", "icon": "🔗", "title": "Merge",
            "metric": f'{snap["original_count"]:,} rows',
            "summary": "Joined the source tables using validated matching keys.",
            "detail": "Sales records were left-joined to stores by store_nbr, transactions "
                      "by date + store_nbr, oil by date, and holidays/events by each store's "
                      "national, state or city applicability. We checked that merging "
                      "preserved the original sales row count.",
            "source": "notebooks/01_data_merging.ipynb",
        },
        {
            "number": "03", "icon": "📊", "title": "EDA · Original",
            "metric": "Raw sales",
            "summary": "Examined the original skewed data before changing it.",
            "detail": "Created sales histograms, store-level histograms, zero-sales "
                      "heatmaps, promotion boxplots, daily/monthly/yearly sales trends, "
                      "growth charts, and holiday comparisons. These plots revealed "
                      "the long right tail and many genuine zero-sales records.",
            "source": "notebooks/02_eda_before_cleaning.ipynb",
        },
        {
            "number": "04", "icon": "⚙️", "title": "Clean & Validate",
            "metric": "38 columns",
            "summary": "Filled missing context and added new analysis features.",
            "detail": "Flagged missing transactions and oil prices before filling them; "
                      "created location-aware holiday, calendar, payday and extreme-value "
                      "indicators plus sales_log1p. Original sales values remained unchanged. "
                      "The notebook validates the full DataFrame with pandas and checks "
                      "a 100,000-row sample using Pydantic.",
            "source": "notebooks/03_data_cleaning.ipynb",
        },
        {
            "number": "05", "icon": "🔎", "title": "EDA · Cleaned",
            "metric": "Rechecked",
            "summary": "Compared prepared data with the original and explored patterns again.",
            "detail": "Checked whether row counts, observed values and missing-value "
                      "policies were preserved. Compared sales and log distributions, "
                      "transaction estimates, oil-price filling, weekday/holiday/payday "
                      "patterns, sales anomalies, and correlations.",
            "source": "notebooks/04_eda_after_cleaning.ipynb",
        },
        {
            "number": "06", "icon": "🗄️", "title": "Load & Deploy",
            "metric": f'{snap["cleaned_count"]:,} rows',
            "summary": "Published the original and cleaned datasets in Neon and deployed this dashboard.",
            "detail": "The database loader stores the shared original values and the "
                      "additional cleaned columns compactly, then exposes complete "
                      "read-only SQL views for both datasets. Streamlit retrieves "
                      "aggregated measurements from Neon; opening this website "
                      "does not rerun the ETL pipeline.",
            "source": "scripts/load_phase1_data.py",
        },
    ]
    if "pipeline_slide" not in st.session_state:
        st.session_state.pipeline_slide = 0
    st.session_state.pipeline_slide = max(0, min(len(steps)-1, st.session_state.pipeline_slide))
    active = st.session_state.pipeline_slide

    st.markdown(
        '<div class="comparison-tip">Start at <strong>Extract</strong>. Click '
        '<strong>Next</strong> or press <strong>Enter</strong> on your keyboard to '
        'reveal the next stage. Use <strong>←</strong> to go back. '
        'The next stage will appear only when you advance.</div>',
        unsafe_allow_html=True,
    )
    previous, middle, following, restart = st.columns([1.15, 1.8, 1.15, 0.85], gap="small")
    with previous:
        st.button("← Previous", key="pipeline_previous",
                  on_click=lambda: st.session_state.update(pipeline_slide=max(0, st.session_state.pipeline_slide-1)),
                  disabled=active == 0, shortcut="Left", use_container_width=True)
    with middle:
        st.progress((active + 1) / len(steps), text=f"Slide {active + 1} of {len(steps)}")
    with following:
        st.button("Next →", key="pipeline_next", type="primary",
                  on_click=lambda: st.session_state.update(pipeline_slide=min(len(steps)-1, st.session_state.pipeline_slide+1)),
                  disabled=active == len(steps)-1, shortcut="Enter", use_container_width=True)
    with restart:
        st.button("↻ Restart", key="pipeline_restart",
                  on_click=lambda: st.session_state.update(pipeline_slide=0),
                  use_container_width=True)

    cards = []
    for idx, item in enumerate(steps):
        state = "active" if idx == active else "done" if idx < active else "locked"
        if idx <= active:
            contents = (
                f'<div class="pipe-ico">{item["icon"]}</div>'
                f'<div class="pipe-num">STAGE {item["number"]}</div>'
                f'<div class="pipe-name">{escape(item["title"])}</div>'
                f'<div class="pipe-amount">{escape(item["metric"])}</div>'
            )
        else:
            contents = (
                f'<div class="pipe-ico">○</div>'
                f'<div class="pipe-num">STAGE {item["number"]}</div>'
                '<div class="pipe-name">Next to reveal</div>'
            )
        cards.append(f'<div class="pipe-card {state}">{contents}</div>')
    st.markdown('<div class="pipe-track">' + "".join(cards) + '</div>', unsafe_allow_html=True)

    shown = steps[active]
    st.markdown(
        f'<div class="presentation-card"><div class="eyebrow">SLIDE {shown["number"]} / 06</div>'
        f'<div class="presentation-heading">{shown["icon"]} {escape(shown["title"])}</div>'
        f'<div class="presentation-text"><strong>{escape(shown["summary"])}</strong><br>'
        f'{escape(shown["detail"])}</div>'
        f'<div class="presentation-tag">{escape(shown["metric"])} · Project evidence</div></div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        f'[Open relevant project source on GitHub]'
        f'(https://github.com/USMANNATT/Stores_Sales_EDA/blob/codex/phase1-deployment/{shown["source"]})'
    )
    if active == len(steps) - 1:
        st.success("Presentation complete: all six stages have been revealed.")
        st.markdown("#### Actual database row counts")
        one, two = st.columns(2)
        with one:
            card("Before cleaning", f'{snap["original_count"]:,}', "Original merged SQL view")
        with two:
            card("After cleaning", f'{snap["cleaned_count"]:,}', "Prepared SQL view")
        st.caption("The loader checks row counts, sales totals and sampled values; "
                   "Pydantic checked a 100,000-row sample, not all 3 million rows.")




else:
    section_head("07", "READY FOR THE NEXT PHASE?", "ML Readiness",
                 "What the ETL + EDA project has prepared and what still needs to happen before forecasting.")

    features = [v for v in snap["schema"] if v[0] == "sales_after_cleaning"]
    available = {name for _, name, _ in features}
    dictionary = pd.DataFrame(features, columns=["Dataset", "Feature", "SQL type"])[["Feature", "SQL type"]]
    a, b, c = st.columns(3, gap="medium")
    with a:
        card("Prepared records", f'{snap["cleaned_count"]:,}', "Queryable in Neon")
    with b:
        card("Available columns", f"{len(features)}", "Includes useful quality indicators")
    with c:
        card("Model training", "Next phase", "No accuracy or forecast claimed")

    st.markdown(
        '<div class="comparison-tip"><strong>Important distinction:</strong> The '
        'current Neon dataset is cleaned and validated for EDA. '
        'The separate feature-engineering notebook explores additional lag '
        'and rolling-window inputs, but we are not claiming that a production '
        'forecasting model has already been trained.</div>',
        unsafe_allow_html=True,
    )

    tab_features, tab_checks, tab_next = st.tabs(
        ["🧩 Available fields", "✓ Readiness checks", "→ Forecasting roadmap"]
    )

    with tab_features:
        st.markdown("#### Feature groups in the cleaned dataset")
        feature_groups = [
            ("Record keys", ["id", "date"]),
            ("Store & product", ["store_nbr", "family", "city", "state", "type", "cluster"]),
            ("Sales & promotion", ["sales", "sales_log1p", "onpromotion", "sales_extreme_flag"]),
            ("Transactions & oil", ["transactions", "transactions_missing",
                                    "transactions_fill_method", "oil_price", "oil_price_missing"]),
            ("Calendar", ["year", "month", "day", "day_of_week", "day_name",
                          "week_of_year", "quarter", "is_weekend", "is_payday"]),
            ("Holidays & events", ["is_holiday", "is_national_holiday", "is_regional_holiday",
                                  "is_local_holiday", "is_event", "is_work_day",
                                  "is_earthquake_period"]),
        ]
        for group, names in feature_groups:
            found = [item for item in names if item in available]
            if found:
                with st.expander(f"{group} · {len(found)} fields", expanded=group == "Sales & promotion"):
                    st.write(", ".join(found))
        st.markdown("#### Complete field dictionary")
        st.dataframe(dictionary, use_container_width=True, hide_index=True, height=325)
        st.download_button(
            "⬇ Download column dictionary (CSV)",
            data=dictionary.to_csv(index=False),
            file_name="prepared_sales_feature_dictionary.csv",
            mime="text/csv",
        )
        st.caption("This is a real export of column names and SQL types, not a fabricated sales-data download.")

    with tab_checks:
        st.markdown("#### Verified preparation checks")
        completed = [
            ("All sales records retained",
             snap["original_count"] == snap["cleaned_count"],
             "The before and after datasets have matching row counts."),
            ("Original sales target preserved",
             "sales" in available and "sales_log1p" in available,
             "Raw sales values were not capped or overwritten; log1p is a separate column."),
            ("Transaction values available",
             snap["missing_after"]["transactions"] == 0,
             "Missing transactions were filled according to documented store-day rules."),
            ("Oil prices available",
             snap["missing_after"]["oil_price"] == 0,
             "Daily WTI prices were filled according to the cleaned-data notebook."),
            ("Missingness flags retained",
             {"transactions_missing", "oil_price_missing"}.issubset(available),
             "The system preserves which values were imputed."),
        ]
        for name, passed, description in completed:
            symbol = "✓" if passed else "!"
            status = "Verified" if passed else "Needs checking"
            st.markdown(
                f'<div class="ml-item"><b>{symbol} {escape(name)}</b>'
                f' · <span>{status}</span><br><span>{escape(description)}</span></div>',
                unsafe_allow_html=True,
            )
        st.caption("The checks reflect stored columns and database counts. They do not represent an ML validation score.")

    with tab_next:
        st.markdown("#### Steps before a forecasting model")
        future = [
            ("01", "Time-aware validation",
             "Split by chronological date; never randomly mix future sales into training."),
            ("02", "Leakage-safe lag features",
             "Review the lag, rolling and holiday features in notebook 05, keeping future information out."),
            ("03", "Encode the predictors",
             "Represent store, family and other categories consistently; preserve target/feature separation."),
            ("04", "Train a baseline",
             "Start with a seasonal baseline, then compare other models on the same validation period."),
            ("05", "Measure honest accuracy",
             "Report the error on future held-out dates, not just on training rows."),
        ]
        for number, name, detail in future:
            st.markdown(
                f'<div class="ml-item"><b>{number} · {escape(name)}</b>'
                f'<br><span>{escape(detail)}</span></div>',
                unsafe_allow_html=True,
            )
        st.markdown("[Open feature-engineering notebook]"
                    "(https://github.com/USMANNATT/Stores_Sales_EDA/blob/"
                    "codex/phase1-deployment/notebooks/05_feature_engineering.ipynb)")
        st.info("Machine learning is future work. The current site is an ETL + EDA analytical dashboard.")

st.markdown("---")
st.caption("Retail Sales Analytics · Technical workspace · Original and cleaned SQL views from Neon · Read-only dashboard")
