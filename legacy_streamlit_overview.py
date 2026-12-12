import os
from pathlib import Path

import pandas as pd
import psycopg
import streamlit as st
from dotenv import load_dotenv

root = Path(__file__).resolve().parent
load_dotenv(root / ".env.local")
load_dotenv(root / ".env")

st.set_page_config(page_title="Retail Sales Analytics", layout="wide")
st.title("Retail Sales Analytics")
st.write("Explore sales across Corporación Favorita stores and product families.")

url = os.getenv("DATABASE_URL")
if not url:
    try:
        url = st.secrets.get("DATABASE_URL")
    except (FileNotFoundError, KeyError):
        url = None
if not url:
    st.info("The dataset connection has not been configured yet.")
    st.stop()


@st.cache_data(ttl=3600, show_spinner="Loading dataset overview…")
def load_overview(database_url):
    with psycopg.connect(database_url, connect_timeout=15) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM public.sales_before_cleaning")
            before_count = cursor.fetchone()[0]
            cursor.execute("""
                SELECT count(*), count(DISTINCT store_nbr), count(DISTINCT family),
                       count(sales), avg(sales::double precision),
                       percentile_cont(0.5) WITHIN GROUP (ORDER BY sales::double precision),
                       stddev_samp(sales::double precision),
                       min(sales::double precision), max(sales::double precision),
                       percentile_cont(0.99) WITHIN GROUP (ORDER BY sales::double precision)
                FROM public.sales_after_cleaning
            """)
            after_count, stores, families, count, mean, median, stddev, low, high, p99 = cursor.fetchone()
            if not count:
                return before_count, after_count, stores, families, None, None

            # The final bin includes all values at or above the 99th percentile.
            # The first 50 bins use the original sales units, with no transformation.
            upper = p99 if p99 > low else high
            if upper == low:
                cursor.execute("SELECT count(*) FROM public.sales_after_cleaning WHERE sales IS NOT NULL")
                bins = [(1, cursor.fetchone()[0])]
                skew = None
            else:
                cursor.execute("""
                    SELECT CASE WHEN sales::double precision >= %s THEN 51
                                ELSE width_bucket(sales::double precision, %s, %s, 50) END AS bin,
                           count(*),
                           sum(power((sales::double precision - %s) / NULLIF(%s, 0), 3))
                    FROM public.sales_after_cleaning
                    WHERE sales IS NOT NULL
                    GROUP BY 1 ORDER BY 1
                """, (upper, low, upper, mean, stddev))
                rows = cursor.fetchall()
                bins = [(row[0], row[1]) for row in rows]
                skew_sum = sum(row[2] or 0 for row in rows)
                skew = count * skew_sum / ((count - 1) * (count - 2)) if count > 2 and stddev else None
            statistics = (count, mean, median, skew, low, high, upper)
            return before_count, after_count, stores, families, statistics, bins


try:
    before, after, stores, families, stats, bins = load_overview(url)
except psycopg.Error:
    st.error("The dataset overview is unavailable. Please check the database connection and dataset tables.")
    st.stop()

st.subheader("Dataset overview")
cols = st.columns(4)
cols[0].metric("Before cleaning", f"{before:,} records")
cols[1].metric("After cleaning", f"{after:,} records")
cols[2].metric("Stores", f"{stores:,}")
cols[3].metric("Product families", f"{families:,}")

if stats is None:
    st.info("The cleaned dataset does not contain sales values yet.")
    st.stop()

count, mean, median, skew, low, high, upper = stats
st.subheader("Cleaned sales distribution")
cols = st.columns(3)
cols[0].metric("Mean sales", f"{mean:,.2f} units")
cols[1].metric("Median sales", f"{median:,.2f} units")
cols[2].metric("Skewness", f"{skew:+.2f}" if skew is not None else "Not defined")
if skew is not None:
    direction = "positively" if skew > 0 else "negatively" if skew < 0 else "symmetrically"
    st.write(f"The cleaned sales distribution is {direction} skewed.")

if upper == low:
    st.write(f"All {count:,} recorded sales values are {low:,.2f} units.")
else:
    counts = dict(bins)
    width = (upper - low) / 50
    chart_data = pd.DataFrame({
        "Sales (units)": [low + width * (i + 0.5) for i in range(50)],
        "Records": [counts.get(i + 1, 0) for i in range(50)],
    }).set_index("Sales (units)")
    st.bar_chart(chart_data, color="#277f91", x_label="Sales (units)", y_label="Number of records")
    st.caption(
        f"The chart shows values below {upper:,.2f} units in 50 equal-width bins. "
        f"The remaining {counts.get(51, 0):,} records are at or above that value; "
        f"the maximum is {high:,.2f} units. All sales values remain in their original units."
    )
