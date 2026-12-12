"""Read-only database analytics for the technical Streamlit dashboard.

Uses the two public Phase 1 views already published by the ETL loader.
No datasets or cloud resources are modified by this module.
"""
from contextlib import contextmanager

import psycopg


@contextmanager
def _connect(database_url):
    """Use transaction-local timeouts compatible with Neon connection pooling."""
    with psycopg.connect(database_url, connect_timeout=15) as conn:
        # SET LOCAL travels as a normal SQL command, not a PgBouncer startup
        # option, and resets automatically at the end of the transaction.
        conn.execute("SET LOCAL statement_timeout = '90000'")
        yield conn


def get_snapshot(database_url):
    """Fast live overview and quality metrics from the two physical dataset tables.

    Read these only once per hour. Expensive percentiles and skewness are
    deliberately computed separately when the user opens the statistics page.
    """
    with _connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT count(*), count(DISTINCT store_nbr), count(DISTINCT family),
                       count(*) FILTER (WHERE sales = 0),
                       count(*) FILTER (WHERE sales IS NULL),
                       min(date), max(date),
                       count(*) FILTER (WHERE transactions IS NULL),
                       count(*) FILTER (WHERE oil_price IS NULL),
                       count(*) FILTER (WHERE holiday_description IS NULL)
                FROM retail_phase1.before_data
            """)
            (original_count, stores, families, zeros, sales_missing,
             start_date, end_date, missing_transactions,
             missing_oil, missing_holiday) = cur.fetchone()

            # cleaned_data is the narrow delta table; avoid a 3M-row view JOIN.
            cur.execute("""
                SELECT count(*),
                       count(*) FILTER (WHERE transactions IS NULL),
                       count(*) FILTER (WHERE oil_price IS NULL),
                       sum(sales_extreme_flag::bigint),
                       sum(transactions_missing::bigint),
                       sum(oil_price_missing::bigint)
                FROM retail_phase1.cleaned_data
            """)
            (cleaned_count, after_tx_missing, after_oil_missing,
             extreme, original_tx_flag, original_oil_flag) = cur.fetchone()

            cur.execute("SELECT pg_database_size(current_database())")
            database_bytes = int(cur.fetchone()[0])

            cur.execute("""
                SELECT table_name, column_name, data_type, udt_name
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name IN ('sales_before_cleaning', 'sales_after_cleaning')
                ORDER BY table_name, ordinal_position
            """)
            schema = cur.fetchall()

    return {
        "original_count": int(original_count), "cleaned_count": int(cleaned_count),
        "stores": int(stores), "families": int(families),
        "zeros": int(zeros), "sales_missing": int(sales_missing),
        "date_from": str(start_date), "date_to": str(end_date),
        "extreme": int(extreme or 0),
        "transactions_missing_flag": int(original_tx_flag or 0),
        "oil_missing_flag": int(original_oil_flag or 0),
        "missing_before": {
            "transactions": int(missing_transactions),
            "oil_price": int(missing_oil),
            "holiday_description": int(missing_holiday),
        },
        "missing_after": {
            "transactions": int(after_tx_missing),
            "oil_price": int(after_oil_missing),
            # The cleaned SQL view explicitly coalesces holiday text to 'No Event'.
            "holiday_description": 0,
        },
        "database_bytes": database_bytes,
        "schema": [(t, c, dt if dt != "USER-DEFINED" else udt)
                   for t, c, dt, udt in schema],
    }


def get_statistics(database_url):
    """Exact statistics on the unchanged sales values from the original table.

    Run only on the Statistics and Before/After pages. No 3M-row join needed.
    """
    with _connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT count(sales),
                       avg(sales::double precision),
                       stddev_samp(sales::double precision),
                       var_samp(sales::double precision),
                       min(sales::double precision),
                       max(sales::double precision),
                       percentile_cont(ARRAY[0.25::double precision,
                                             0.5::double precision,
                                             0.75::double precision,
                                             0.9::double precision,
                                             0.99::double precision])
                           WITHIN GROUP (ORDER BY sales::double precision)
                FROM retail_phase1.before_data
            """)
            n, mean, std, variance, low, high, percentiles = cur.fetchone()
            skewness = None
            if n > 2 and std and std > 0:
                cur.execute("""
                    SELECT sum(power((sales::double precision - %s) / %s, 3))
                    FROM retail_phase1.before_data
                    WHERE sales IS NOT NULL
                """, (mean, std))
                third = cur.fetchone()[0]
                if third is not None:
                    skewness = n * float(third) / ((n-1) * (n-2))

    qs = list(percentiles or [])
    return {
        "mean": float(mean) if mean is not None else None,
        "median": float(qs[1]) if len(qs) >= 2 else None,
        "std": float(std) if std is not None else None,
        "variance": float(variance) if variance is not None else None,
        "min": float(low) if low is not None else None,
        "max": float(high) if high is not None else None,
        "skewness": skewness,
        "percentiles": dict(zip(("25th", "50th", "75th", "90th", "99th"),
                                [float(v) for v in qs])),
    }


def get_histogram(database_url, total_rows, max_units=500, bins=25, column="sales"):
    """Exact range counts, divided by all sales records (not only the zoom)."""
    if column not in ("sales", "sales_log1p"):
        raise ValueError("Unexpected histogram column.")
    if not (0 < max_units <= 150000 and 5 <= bins <= 100):
        raise ValueError("Invalid histogram bounds.")
    # Identifier comes from this fixed allowlist, never from unchecked user input.
    table = ("retail_phase1.before_data" if column == "sales"
             else "retail_phase1.cleaned_data")
    with _connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                SELECT least(%s, greatest(1, width_bucket({column}::double precision,
                                            0::double precision, %s::double precision, %s))),
                       count(*)
                FROM {table}
                WHERE {column} IS NOT NULL AND {column} >= 0 AND {column} <= %s
                GROUP BY 1 ORDER BY 1
            """, (bins, max_units, bins, max_units))
            counts = {int(bucket): int(num) for bucket, num in cur.fetchall()}
    width = max_units / bins
    precision = 2 if column == "sales_log1p" else 0
    return [
        {
            "range": f"{i * width:,.{precision}f}–{(i + 1) * width:,.{precision}f}",
            "from": i * width, "to": (i + 1) * width,
            "records": counts.get(i + 1, 0),
            "percent": 100 * counts.get(i + 1, 0) / total_rows if total_rows else 0,
        }
        for i in range(bins)
    ]


def get_fill_methods(database_url):
    with _connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT transactions_fill_method::text, count(*)
                FROM retail_phase1.cleaned_data
                GROUP BY 1 ORDER BY 2 DESC
            """)
            return [(method or "Unknown", int(n)) for method, n in cur.fetchall()]



def get_comparison_samples(database_url):
    """Same IDs shown before and after, prioritizing rows changed by filling.

    Select a handful of source records first, then join via indexed IDs.
    This avoids a huge joined view or exposing any confidential credentials.
    """
    with _connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                WITH selected AS (
                    SELECT id, date, store_nbr, family::text AS family,
                           sales, transactions, oil_price
                    FROM retail_phase1.before_data
                    WHERE transactions IS NULL OR oil_price IS NULL
                    ORDER BY id
                    LIMIT 8
                )
                SELECT b.id, b.date, b.store_nbr, b.family, b.sales,
                       b.transactions AS before_transactions,
                       c.transactions AS after_transactions,
                       b.oil_price AS before_oil_price,
                       c.oil_price AS after_oil_price,
                       c.transactions_fill_method::text AS fill_method
                FROM selected b
                JOIN retail_phase1.cleaned_data c ON b.id = c.id
                ORDER BY b.id
            """)
            columns = [item.name for item in cur.description]
            return columns, cur.fetchall()


def get_sample(database_url):
    with _connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT date, store_nbr, family::text, sales, onpromotion,
                       transactions, oil_price, sales_log1p
                FROM public.sales_after_cleaning ORDER BY id LIMIT 8
            """)
            cols = [desc.name for desc in cur.description]
            return cols, cur.fetchall()


def duplicate_key_count(database_url):
    """Slow optional integrity check; run only on explicit request."""
    with _connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT count(*) - count(DISTINCT (date, store_nbr, family))
                FROM retail_phase1.before_data
            """)
            return int(cur.fetchone()[0])
