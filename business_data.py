"""Read-only, low-memory queries for the real-data Store Manager dashboard.

The project stores 3 million original records and a separate cleaned-delta
table. Do not join both complete tables for each visitor: store-level sales
are read directly from the original table, and cleaned store-day attributes
are added using a small set of indexed IDs.
"""
import pandas as pd

from technical_data import _connect


def _frame(cursor):
    return pd.DataFrame.from_records(
        cursor.fetchall(), columns=[column.name for column in cursor.description]
    )


def list_stores(database_url):
    """Real, unique store numbers and locations (not illustrative choices)."""
    with _connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT store_nbr, city::text AS city, state::text AS state
                FROM retail_phase1.before_data
                GROUP BY store_nbr, city, state
                ORDER BY store_nbr
            """)
            stores = _frame(cursor)
    if stores.empty or stores["store_nbr"].duplicated().any():
        raise ValueError("Store lookup is empty or has conflicting locations.")
    return stores


def load_store_detail(database_url, store_nbr):
    """One store's original sales with actual cleaned store-day annotations.

    The matching cleaned fields (transactions, oil, calendar and holiday flags)
    are identical across product families on the same store/date. We only
    query cleaned_data for one real row ID per store-day, then broadcast those
    fields to the corresponding family rows. All sales remain exact values.
    """
    store_nbr = int(store_nbr)
    if store_nbr < 1 or store_nbr > 54:
        raise ValueError("Invalid store number.")

    with _connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, date, family::text AS family, sales,
                       onpromotion, holiday_description
                FROM retail_phase1.before_data
                WHERE store_nbr = %s
                ORDER BY date, id
            """, (store_nbr,))
            detail = _frame(cursor)
            if detail.empty:
                raise ValueError("No recorded sales for this store.")

            # Only about one ID per observed store-day (~1,600 IDs) is needed,
            # not a 50,000+ row join against cleaned_data.
            anchors = detail[["id", "date"]].drop_duplicates("date").copy()
            identifiers = [int(x) for x in anchors["id"].to_list()]
            cursor.execute("""
                SELECT id, transactions, transactions_missing,
                       transactions_fill_method::text AS transactions_fill_method,
                       oil_price, is_holiday, is_event, is_work_day, is_payday
                FROM retail_phase1.cleaned_data
                WHERE id = ANY(%s)
            """, (identifiers,))
            prepared = _frame(cursor)

    if len(prepared) != len(anchors):
        raise ValueError("Some store-days have no prepared data. Refusing an incomplete dashboard.")

    # Two validated small joins in pandas, instead of one enormous SQL join.
    prepared_days = anchors.merge(prepared, on="id", how="left", validate="one_to_one")
    detail = detail.merge(
        prepared_days.drop(columns=["id"]), on="date", how="left",
        validate="many_to_one"
    ).drop(columns=["id"])
    if detail["transactions"].isna().any() or detail["oil_price"].isna().any():
        raise ValueError("Cleaned store-day values are missing unexpectedly.")
    detail["date"] = pd.to_datetime(detail["date"])
    detail = detail.sort_values(["date", "family"]).reset_index(drop=True)
    return detail


def load_monthly_benchmarks(database_url):
    """Real monthly comparisons for 54 stores; cached separately for reuse.

    The compact result has about 3,000 rows rather than 3 million rows.
    SQL only reads the original sales quantities, which cleaning preserves.
    """
    with _connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT store_nbr,
                       min(city::text) AS city, min(state::text) AS state,
                       date_trunc('month', date)::date AS month,
                       sum(sales::double precision) AS sales,
                       count(DISTINCT date) AS recorded_days
                FROM retail_phase1.before_data
                GROUP BY store_nbr, date_trunc('month', date)
                ORDER BY store_nbr, month
            """)
            monthly = _frame(cursor)
    if monthly.empty:
        raise ValueError("Monthly peer benchmarks are unavailable.")
    monthly["month"] = pd.to_datetime(monthly["month"])
    return monthly


def load_manager_data(database_url, store_nbr):
    """Compatibility helper for callers that need both datasets."""
    return {
        "detail": load_store_detail(database_url, store_nbr),
        "monthly": load_monthly_benchmarks(database_url),
    }
