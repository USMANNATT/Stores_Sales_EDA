"""Store-specific sales scenarios after the last observed date."""
import math
import secrets

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import manager as m, theme
from lib.forecast import forecast

store = st.session_state.get("mgr_store")
if store is None:
    st.switch_page("views/mgr_stores.py")

theme.page_title(f"Business overview · Store {store}", "Sales <em>forecast</em>",
                 "Recorded sales end on 15 August 2017. September is the first full forecast month.")
st.page_link("views/mgr_dashboard.py", label="Back to store overview", icon=":material/arrow_back:")
left, right = st.columns(2)
month = left.selectbox("Forecast month", range(8, 13), index=1,
                       format_func=lambda n: "Aug 2017 · 16–31" if n == 8 else f"{m.MONTHS[n-1]} 2017")
mode = right.selectbox("Promotions from September", ["Historical average", "Random historical sample"])
seed = None
if mode == "Random historical sample":
    key = f"sample_seed_{store}"
    if st.button("Resample promotions") or key not in st.session_state:
        st.session_state[key] = secrets.randbits(32)
    seed = st.session_state[key]

with st.spinner("Estimating daily demand…"):
    future = forecast(store, seed)
period = future[future.index.month == month]
day = pd.Timestamp(st.selectbox("Daily forecast", period.index.to_list(),
                               format_func=lambda d: d.strftime("%A, %d %B %Y"), key=f"fc_date_{month}"))
daily = period.sum(axis=1)
theme.stats([(theme.fmt(daily.sum()), "forecast units in period"),
             (theme.fmt(daily.loc[day]), "units on selected day"),
             (theme.fmt(daily.mean()), "average units a day"),
             (daily.idxmax().strftime("%d %b"), "highest demand")])
theme.chapter("Demand", "Daily sales forecast")
fig = go.Figure(go.Scatter(x=daily.index, y=daily.values, mode="lines+markers",
    line=dict(color=theme.PERSIMMON, width=2.5), marker=dict(size=6),
    hovertemplate="%{x|%d %b} · %{y:,.1f} units<extra></extra>"))
fig.add_vline(x=day.to_pydatetime(), line_color=theme.TEAL, line_dash="dot")
fig.update_layout(xaxis_title="Day of month", yaxis_title="Predicted units sold", yaxis_rangemode="tozero")
theme.chart(fig, height=360)
st.caption("The dotted line marks your selected day. All values are estimates across 33 product families.")

theme.chapter("Reorder", "Stock planner")
a, b = st.columns(2)
family = a.selectbox("Product family", list(period.columns), format_func=m.nice)
span = b.selectbox("Planning period", ["Forecast month", "Selected day"])
a, b = st.columns(2)
stock = a.number_input("Units on hand at the start", min_value=0, value=None,
                       key=f"stock_{store}_{family}_{month}_{span}_{day.day if span == 'Selected day' else 0}")
buffer = b.number_input("Safety buffer (%)", 0, 100, 10)
demand = period[family].sum() if span == "Forecast month" else period.loc[day, family]
suggestion = ("Enter stock on hand to calculate additional units." if stock is None else
              f"Suggested additional stock: {max(0, math.ceil(demand * (1 + buffer / 100) - stock)):,} units.")
theme.insight(f"{m.nice(family)} · {theme.fmt(demand)} units expected", suggestion)
st.caption("Demand plus your buffer, less available stock. Incoming deliveries are excluded. No order is placed.")
theme.chapter("Products", "Forecast by family")
table = pd.DataFrame({"Selected day · units": period.loc[day], "Period · units": period.sum()})
table.index = table.index.map(m.nice)
st.dataframe(table.rename_axis("Family").sort_values("Period · units", ascending=False).round(1), width="stretch")
st.caption("Project 2 gradient boosting model · August uses scheduled promotions. Later dates use the rounded "
           "average or a random past promotion count for the same store, family and weekday. Calendar and "
           "holiday flags follow 2017. Oil stays at the 15 August price of $47.57. Estimates are not actual sales.")
