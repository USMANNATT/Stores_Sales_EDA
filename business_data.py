"""Read-only sales data for the store manager dashboard.

Sales are units, not revenue. Transactions describe a store-day and repeat
for each product family, so callers must deduplicate them by store and date.
"""
import pandas as pd

from technical_data import _connect


def _frame(cursor):
    return pd.DataFrame.from_records(
        cursor.fetchall(), columns=[column.name for column in cursor.description]
    )


def list_stores(database_url):
    """Return actual store numbers and their city and state from the dataset."""
    with _connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT store_nbr, city::text AS city, state::text AS state
                FROM retail_phase1.before_data
                GROUP BY store_nbr, city, state
                ORDER BY store_nbr
            """)
            stores = _frame(cursor)
    if stores["store_nbr"].duplicated().any():
        raise ValueError("A store has more than one recorded city or state.")
    return stores


def load_manager_data(database_url, store_nbr):
    """Load the selected store's *prepared* records and real store benchmarks.

    The original sales data is preserved in before_data and only the cleaned
    additions live in cleaned_data. Join on ID after filtering for one store.
    Family-day rows retain day flags and imputation provenance. Benchmarks
    come from recorded sales for all actual stores, never simulated values.
    """
    store_nbr = int(store_nbr)
    if not 1 <= store_nbr <= 54:
        raise ValueError("Store number must be between 1 and 54.")

    with _connect(database_url) as connection:
        # Neon free compute is much happier with index lookups for the selected
        # store than a full three-million-row hash join between both tables.
        connection.execute("SET LOCAL enable_hashjoin = off")
        connection.execute("SET LOCAL enable_mergejoin = off")
        connection.execute("SET LOCAL max_parallel_workers_per_gather = 0")
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT b.date, b.family::text AS family, b.sales,
                       b.onpromotion, c.transactions,
                       c.transactions_missing,
                       c.transactions_fill_method::text AS transactions_fill_method,
                       c.oil_price, b.holiday_description,
                       c.is_holiday, c.is_event, c.is_work_day, c.is_payday
                FROM retail_phase1.before_data b
                JOIN retail_phase1.cleaned_data c ON c.id = b.id
                WHERE b.store_nbr = %s
                ORDER BY b.date, b.family
            """, (store_nbr,))
            detail = _frame(cursor)
            if detail.empty:
                raise ValueError("The selected store has no cleaned sales records.")

            # Real peer benchmarks across all 54 stores, grouped by month.
            # One family-day is one record; recorded_days counts dates, not
            # the 33 product-family rows that repeat each store-day.
            cursor.execute("""
                SELECT store_nbr, city::text AS city, state::text AS state,
                       date_trunc('month', date)::date AS month,
                       sum(sales::double precision) AS sales,
                       count(DISTINCT date) AS recorded_days
                FROM retail_phase1.before_data
                GROUP BY store_nbr, city, state, date_trunc('month', date)
                ORDER BY store_nbr, month
            """)
            monthly = _frame(cursor)

    detail["date"] = pd.to_datetime(detail["date"])
    monthly["month"] = pd.to_datetime(monthly["month"])
    if detail["date"].isna().any() or monthly["month"].isna().any():
        raise ValueError("Sales data contains invalid dates.")
    return {"detail": detail, "monthly": monthly}
