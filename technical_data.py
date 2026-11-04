"""Read-only database analytics for the technical Streamlit dashboard.

Uses the two public Phase 1 views already published by the ETL loader.
No datasets or cloud resources are modified by this module.
"""
import math

import psycopg


def _connect(database_url):
    # The dashboard only issues SELECT statements. Guard against hanging queries.
    return psycopg.connect(database_url, connect_timeout=15,
                           options="-c statement_timeout=120000")


def get_snapshot(database_url):
    """Exact, live statistics from original and cleaned SQL views."""
    with _connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM public.sales_before_cleaning")
            original_count = int(cur.fetchone()[0])

            cur.execute("""
                SELECT count(*),
                       count(DISTINCT store_nbr),
                       count(DISTINCT family),
                       count(*) FILTER (WHERE sales = 0),
                       count(*) FILTER (WHERE sales IS NULL),
                       avg(sales::double precision),
                       stddev_samp(sales::double precision),
                       var_samp(sales::double precision),
                       min(sales::double precision),
                       max(sales::double precision),
                       percentile_cont(ARRAY[0.25, 0.5, 0.75, 0.9, 0.99])
                           WITHIN GROUP (ORDER BY sales::double precision),
                       min(date), max(date),
                       sum(sales_extreme_flag::bigint),
                       sum(transactions_missing::bigint),
                       sum(oil_price_missing::bigint)
                FROM public.sales_after_cleaning
            """)
            (n, stores, families, zeros, sales_missing, mean, std, variance,
             minimum, maximum, percentiles, start_date, end_date, extreme,
             transactions_imputed, oil_imputed) = cur.fetchone()
            n = int(n)
            mean = float(mean) if mean is not None else None
            std = float(std) if std is not None else None

            skewness = None
            if n > 2 and std and std > 0:
                cur.execute("""
                    SELECT sum(power((sales::double precision - %s) / %s, 3))
                    FROM public.sales_after_cleaning WHERE sales IS NOT NULL
                """, (mean, std))
                m3 = cur.fetchone()[0]
                if m3 is not None:
                    skewness = n * float(m3) / ((n - 1) * (n - 2))

            cur.execute("""
                SELECT count(*) FILTER (WHERE transactions IS NULL),
                       count(*) FILTER (WHERE oil_price IS NULL),
                       count(*) FILTER (WHERE holiday_description IS NULL)
                FROM public.sales_before_cleaning
            """)
            original_missing = cur.fetchone()

            cur.execute("""
                SELECT count(*) FILTER (WHERE transactions IS NULL),
                       count(*) FILTER (WHERE oil_price IS NULL),
                       count(*) FILTER (WHERE holiday_description IS NULL)
                FROM public.sales_after_cleaning
            """)
            cleaned_missing = cur.fetchone()

            cur.execute("SELECT pg_database_size(current_database())")
            db_size = int(cur.fetchone()[0])

            cur.execute("""
                SELECT table_name, column_name, data_type, udt_name
                FROM information_schema.columns
                WHERE table_schema='public'
                  AND table_name IN ('sales_before_cleaning', 'sales_after_cleaning')
                ORDER BY table_name, ordinal_position
            """)
            schema = cur.fetchall()

    qs = list(percentiles or [])
    return {
        "original_count": original_count, "cleaned_count": n,
        "stores": int(stores), "families": int(families),
        "zeros": int(zeros), "sales_missing": int(sales_missing),
        "mean": mean, "median": float(qs[1]) if len(qs) > 1 else None,
        "std": std, "variance": float(variance) if variance is not None else None,
        "min": float(minimum) if minimum is not None else None,
        "max": float(maximum) if maximum is not None else None,
        "percentiles": dict(zip(("25th", "50th", "75th", "90th", "99th"), [float(v) for v in qs])),
        "skewness": skewness,
        "date_from": str(start_date), "date_to": str(end_date),
        "extreme": int(extreme or 0),
        "transactions_missing_flag": int(transactions_imputed or 0),
        "oil_missing_flag": int(oil_imputed or 0),
        "missing_before": dict(zip(("transactions", "oil_price", "holiday_description"), map(int, original_missing))),
        "missing_after": dict(zip(("transactions", "oil_price", "holiday_description"), map(int, cleaned_missing))),
        "database_bytes": db_size,
        "schema": [(t, c, dt if dt != "USER-DEFINED" else udt)
                   for t, c, dt, udt in schema],
    }


def get_histogram(database_url, total_rows, max_units=500, bins=25, column="sales"):
    """Exact range counts, divided by all sales records (not only the zoom)."""
    if column not in ("sales", "sales_log1p"):
        raise ValueError("Unexpected histogram column.")
    if not (0 < max_units <= 150000 and 5 <= bins <= 100):
        raise ValueError("Invalid histogram bounds.")
    # Identifier comes from this fixed allowlist, never from unchecked user input.
    with _connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                SELECT least(%s, greatest(1, width_bucket({column}::double precision,
                                            0::double precision, %s::double precision, %s))),
                       count(*)
                FROM public.sales_after_cleaning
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
                FROM public.sales_after_cleaning
                GROUP BY 1 ORDER BY 2 DESC
            """)
            return [(method or "Unknown", int(n)) for method, n in cur.fetchall()]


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
                FROM public.sales_after_cleaning
            """)
            return int(cur.fetchone()[0])
