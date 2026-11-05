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
    """Return all years of one store's cleaned detail and all-store monthly sales.

    The sales fields used for monthly comparisons are identical in the two
    validated datasets. Aggregating the before table avoids a 3-million-row
    join. The selected store's detail comes from the cleaned dataset view.
    """
    store_nbr = int(store_nbr)
    with _connect(database_url) as connection:
        # A hash join over both three-million-row tables exceeds the free
        # compute's memory. Restrict the first table and use the ID index.
        connection.execute("SET LOCAL enable_hashjoin = off")
        connection.execute("SET LOCAL max_parallel_workers_per_gather = 0")
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT date, store_nbr, family::text AS family, sales,
                       onpromotion, city::text AS city, state::text AS state,
                       transactions, transactions_missing,
                       transactions_fill_method::text AS transactions_fill_method,
                       oil_price, oil_price_missing, holiday_type, holiday_locale,
                       holiday_locale_name, holiday_description, holiday_transferred,
                       is_holiday, is_national_holiday, is_regional_holiday,
                       is_local_holiday, is_event, is_work_day, is_payday,
                       sales_extreme_flag
                FROM public.sales_after_cleaning
                WHERE store_nbr = %s
                ORDER BY date, family
            """, (store_nbr,))
            detail = _frame(cursor)
            if detail.empty:
                raise ValueError("The selected store has no cleaned sales records.")
            cursor.execute("""
                SELECT store_nbr, city::text AS city, state::text AS state,
                       date_trunc('month', date)::date AS month,
                       sum(sales) AS sales, count(DISTINCT date) AS recorded_days,
                       count(*) AS row_count,
                       count(*) FILTER (WHERE sales = 0) AS zero_sales_rows
                FROM retail_phase1.before_data
                GROUP BY store_nbr, city, state, date_trunc('month', date)
                ORDER BY store_nbr, month
            """)
            monthly = _frame(cursor)
    detail["date"] = pd.to_datetime(detail["date"])
    monthly["month"] = pd.to_datetime(monthly["month"])
    return {"detail": detail, "monthly": monthly}
