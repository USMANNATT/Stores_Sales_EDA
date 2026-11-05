# Stores Sales ETL and EDA — project context and AI handoff

Last reviewed: **2026-11-02**. Read this file before continuing the project. It is a context document, not a request to execute every code block.

## 1. Purpose and current state

This project combines Ecuador store sales with store metadata, store-day transaction counts, daily oil prices, and holidays/events. The implemented work includes data integration, exploratory checks, and Part 2 plots of sales distributions and daily/monthly trends. Cleaning and transformation are implemented in notebook 03 (transactions, oil, holiday flags, sales flags, date features, dtypes, Pydantic validation) and post-cleaning EDA in notebook 04; see "Data cleaning and post-cleaning EDA — 2026-11-04" at the end of this file. No forecasting model is implemented.

The active workflow is the four numbered notebooks listed below. [`notebooks/main.ipynb`](notebooks/main.ipynb) is retained as the original combined reference; it is not automatically synchronized with the split notebooks. There is no `main.py` in this repository. Contributors are identified in the notebook as Usman (stores), Anas (transactions), Muhammad Tahir Hussain (oil), and Hamza Noor (holidays/events). Part 2 contains sections labeled Usman and Anas.

`hamzanoor` was originally merged into local `main` in commit `5f41a91`, including saved local notebook changes and the variable rename. For GitHub publication, its counterpart is `18ba825`: only unpublished history was rebuilt to exclude datasets and saved notebook outputs, while preserving authors, messages, and merge-parent order. The original history remains on a local backup branch. See section 14 for the mapping and verification scope.

**Evidence boundary:** numeric findings below come from outputs and explanations already saved in the notebook. They are historical observations, not a fresh end-to-end run on 2026-10-28. Saved outputs may predate source edits. Refresh the findings after changing inputs or merge logic. Documentation validation does not establish that the full pipeline has run successfully today.

## 2. Files, runtime, and input grain

```text
Stores_Sales_EDA/
├── README.md
├── .gitignore
├── notebooks/
│   └── main.ipynb
└── files/
    ├── train.csv
    ├── stores.csv
    ├── transactions.csv
    ├── oil.csv
    └── holidays_events.csv
```

Run the notebook from `notebooks/`, with its working directory set there, so `../files/` resolves inside this project. Use a Python environment with pandas, NumPy, matplotlib, seaborn, ipywidgets, and Jupyter/IPython; dependency versions are not pinned in this repository. The code uses pandas cross joins. `display()` is supplied by the notebook environment; a Python script needs `from IPython.display import display`.

| Input | Recorded rows × columns | Grain / purpose |
| --- | --- | --- |
| `train.csv` | 3,000,888 × 6 | Sales observations by date, store, and product family, with `id`, `sales`, `onpromotion` |
| `stores.csv` | 54 × 5 | One store per `store_nbr`; city, state, type, cluster |
| `transactions.csv` | 83,488 × 3 | Store-day transaction count, keyed by `date`, `store_nbr` |
| `oil.csv` | 1,218 × 2 | Dated `dcoilwtico` values; some dates/prices are missing |
| `holidays_events.csv` | 350 × 6 | Dated events with type, locale, locale name, description, transferred status |

A transaction count is a **store-day** measure repeated across product-family rows after merging. Do not sum that repeated column across families to estimate store-day transactions. `sales` and `transactions` measure different things.

## 3. Load inputs

The notebook imports pandas first. The following loading cell is copied from the notebook. Date parsing changes the in-memory date columns to datetime values; it does not edit source CSVs.

```python
import pandas as pd
```

```python

path = "../files/" # Folder containing CSV files

train = pd.read_csv(path + "train.csv", parse_dates=["date"])

stores = pd.read_csv(path + "stores.csv")

transactions = pd.read_csv(path + "transactions.csv", parse_dates=["date"])

oil = pd.read_csv(path + "oil.csv", parse_dates=["date"])

holidays = pd.read_csv(path + "holidays_events.csv", parse_dates=["date"])
```

Recorded checks: `train`, `stores`, `transactions`, and `holidays` had no null values in their original columns. Oil contained 43 missing prices. Merge-generated null values are discussed below.

## 4. Pipeline overview and naming

| Step | Left input → right input | Join key / rule | Output variable | Recorded shape |
| --- | --- | --- | --- | --- |
| Stores | `train` → `stores` | Left; `store_nbr`; many-to-one | `train_stores_merged` | 3,000,888 × 10 after removing `_merge` |
| Transactions | Stores result → `transactions` | Left; `date`, `store_nbr`; many-to-one | `train_stores_transactions_merged` | 3,000,888 × 11 |
| Oil | Transactions result → `oil_prices` | Left; `date` | `train_stores_transactions_oil_merged` | 3,000,888 × 12 |
| Holidays | Oil result → aggregated store-day events | Left; `date`, `store_nbr`; many-to-one | `train_stores_transactions_oil_holidays_merged` | 3,000,888 × 17 |

The old `train_sales_merged` variable and its downstream variants were renamed to use `train_stores...`. Use the names in this table for future code. CSV filenames intentionally retain `train_sales...` for compatibility; they are not variable names.

The following sections reproduce every existing merge call and the associated transformations needed to understand the pipeline. Code blocks refer to shared notebook state and should be read or run in order. Diagnostic joins create separate analysis objects and do not replace the main dataset.

## 5. Stores merge — notebook section 4

### Code and effect

A left join adds `city`, `state`, store `type`, and `cluster` to every train row. `validate="many_to_one"` rejects duplicated store keys on the right. `indicator=True` temporarily creates `_merge`, making the intermediate result 11 columns.

```python
train_stores_merged = pd.merge(
    train,
    stores,
    on="store_nbr",
    how="left",
    validate="many_to_one",
    indicator=True
)

display(train_stores_merged.head())
```

```python
print("Before Merge:", len(train))
print("After Merge:", len(train_stores_merged))

assert len(train) == len(train_stores_merged), \
    "Error :row count changed after merging!"

print("Row count verification passed")
print(train_stores_merged.shape)
```

```python
print(train_stores_merged["_merge"].value_counts())
```

Remove `_merge` after inspecting matches, leaving 10 columns. This mutates the variable binding, not the source CSV. The drop cell must run after the merge cell; running it twice without rebuilding the DataFrame raises a missing-column error.

```python
# run the below lines just once
# print(train_stores_merged["_merge"].value_counts)
train_stores_merged = train_stores_merged.drop(columns=["_merge"])
display(train_stores_merged)
```

### Recorded findings

- 54 unique stores, zero duplicate `store_nbr` values in `stores`; both store-key columns were `int64`.
- All 3,000,888 sales rows matched a store (`both`); no `left_only` or `right_only` rows.
- Row count stayed 3,000,888. The final store-enriched frame has 10 columns.
- The commented `value_counts` line lacks `()`; the executable check above uses `value_counts()` correctly.

## 6. Transactions merge — notebook section 5

### Main merge and effect

The join adds one `transactions` column per store/date, repeating that store-day value across applicable sales-family rows. Missing keys remain `NaN`. `validate="many_to_one"` rejects duplicated right-side store/date keys.

```python
# 5.3 Merge sales + stores with transactions

train_stores_transactions_merged = pd.merge(
    train_stores_merged,
    transactions,
    on=["date", "store_nbr"],
    how="left",
    validate="many_to_one"
)

display(train_stores_transactions_merged.head())
```

```python
# 5.4 Verify the merge

print("Original sales + stores shape:", train_stores_merged.shape)
print("Merged dataset shape:", train_stores_transactions_merged.shape)

print("\nOriginal row count:", len(train_stores_merged))
print("Merged row count:", len(train_stores_transactions_merged))

assert len(train_stores_merged) == len(train_stores_transactions_merged), (
    "Error: The row count changed after merging!"
)

print("\nRow count verification passed!")
```

### Diagnostic merge: verify that missing keys are absent from the source

First derive the missing store/date keys. This filtered view and deduplication are diagnostic; they do not remove rows from the main merged frame.

```python
# 5.6 Investigate missing transaction records

missing_rows = train_stores_transactions_merged[
    train_stores_transactions_merged["transactions"].isna()
]

missing_keys = missing_rows[
    ["date", "store_nbr"]
].drop_duplicates()

print("Missing sales rows:", len(missing_rows))
print("Unique missing date-store combinations:", len(missing_keys))

print("\nDate range of missing records:")
print("First missing date:", missing_keys["date"].min())
print("Last missing date:", missing_keys["date"].max())

print("\nFirst 10 missing date-store combinations:")
display(missing_keys.head(10))
```

This left join checks those keys against the source transactions keys. Its `_merge` column belongs to `missing_key_check`, not the main dataset.

```python
# 5.7 Investigate missing keys in the source transactions table

missing_key_check = missing_keys.merge(
    transactions[["date", "store_nbr"]],
    on=["date", "store_nbr"],
    how="left",
    indicator=True
)

print("Missing keys checked:", len(missing_key_check))

print("\nKey matching results:")
print(missing_key_check["_merge"].value_counts())

print("\nSample keys that did not match:")
display(
    missing_key_check.loc[
        missing_key_check["_merge"] == "left_only",
        ["date", "store_nbr"]
    ].head(10)
)
```

### Recorded findings and interpretation

- Source transactions: 83,488 rows and zero duplicate `(date, store_nbr)` keys; dates run from 2013-01-01 through 2017-08-15.
- Main result: 3,000,888 rows × 11 columns, with 245,784 missing transaction values across 7,448 distinct store/date keys.
- All 7,448 missing keys were `left_only` in the diagnostic merge, confirming their absence from the transaction source. Their dates range from 2013-01-01 to 2017-04-19.
- On 2013-01-01, 53 of 54 stores lacked a transaction record. All 54 stores had at least one missing transaction date somewhere in the analysis.
- Of the 7,448 missing keys, 1,216 fell on a date listed in the holidays table and 6,232 did not. This diagnostic is date-only; it does not check local/regional applicability or establish that a holiday caused missing transactions.
- Store 52's sales rows span 2013-01-01 to 2017-08-15, but its transaction records begin 2017-04-20. The 51,678 earlier sales rows had zero positive sales and total sales of 0.
- Across all rows missing transactions, 242,536 had zero sales and **3,248 had positive sales**, with total sales of approximately 2,382,033.937588 across the missing-transaction rows.
- Store 10 on 2013-06-19 is a concrete positive-sales example with no source transaction row: saved explanations cite Beverages 515, Cleaning 695, and Grocery I 1,785.

**Existing decision:** retain missing transactions as `NaN`. Positive sales demonstrate that a missing transaction record cannot generally be interpreted as zero transactions. Do not apply a blanket zero fill without a new, justified policy.

### Intermediate export

This writes/overwrites a derived CSV in `files/`; it does not overwrite an input CSV.

```python
# Save the merged dataset in the Project_01 folder

output_path = path + "train_sales_transactions_merged.csv"

train_stores_transactions_merged.to_csv(output_path, index=False)

print("Saved to:", output_path)
```

The notebook documents an earlier `../../` output path that caused `PermissionError`. That path is superseded by the current `path + filename` export inside `files/`.

## 7. Oil preparation and merge — notebook section 6

### Prepare the right-hand dataset

Select and copy the two oil columns, rename `dcoilwtico` to `oil_price`, ensure datetime dates, and sort them. This creates `oil_prices`; the loaded `oil` frame is not renamed in place.

```python
oil_prices = oil[["date", "dcoilwtico"]].copy()
oil_prices = oil_prices.rename(columns={"dcoilwtico": "oil_price"})
oil_prices["date"] = pd.to_datetime(oil_prices["date"])
oil_prices = oil_prices.sort_values("date")

print("Oil data rows:", len(oil_prices))
print("First oil date:", oil_prices["date"].min())
print("Last oil date:", oil_prices["date"].max())
print("Missing oil prices:", oil_prices["oil_price"].isna().sum())
print("Duplicate oil dates:", oil_prices["date"].duplicated().sum())

display(oil_prices.head())
```

### Merge and effect

Copy the transactions result, ensure its date type, and add the daily `oil_price` with a left join. Oil is a date-level value repeated across stores and product families. No filling or interpolation occurs.

```python
train_stores_transactions_oil_merged = train_stores_transactions_merged.copy()
train_stores_transactions_oil_merged["date"] = pd.to_datetime(train_stores_transactions_oil_merged["date"])

train_stores_transactions_oil_merged = pd.merge(
    train_stores_transactions_oil_merged,
    oil_prices[["date", "oil_price"]],
    on="date",
    how="left"
)

print("Rows before merge:", len(train_stores_transactions_merged))
print("Rows after merge:", len(train_stores_transactions_oil_merged))
print("Columns before merge:", len(train_stores_transactions_merged.columns))
print("Columns after merge:", len(train_stores_transactions_oil_merged.columns))

display(train_stores_transactions_oil_merged.head())
```

### Existing validation and export

This cell also builds diagnostic subsets for missing prices and writes the intermediate CSV. Unlike the other main joins, the oil merge currently has no `validate="many_to_one"`. Its row-count check prints a warning rather than raising an exception. These are limitations of the current implementation; do not describe them as enforced constraints.

```python
rows_before = len(train_stores_transactions_merged)
rows_after = len(train_stores_transactions_oil_merged)
duplicate_oil_dates = oil_prices["date"].duplicated().sum()
missing_oil_rows = train_stores_transactions_oil_merged[
    train_stores_transactions_oil_merged["oil_price"].isna()
]
missing_oil_dates = missing_oil_rows[["date"]].drop_duplicates()

print("Rows before merge:", rows_before)
print("Rows after merge:", rows_after)

if rows_before == rows_after:
    print("Row count check: passed — the row count did not change.")
else:
    print("Row count check: warning — the row count changed.")

print("Duplicate dates in oil data:", duplicate_oil_dates)
print("Rows without an oil price after merge:", len(missing_oil_rows))
print("Unique dates without an oil price:", len(missing_oil_dates))

if len(missing_oil_rows) == 0:
    print("Missing oil price check: all merged rows have an oil price.")
else:
    print("Missing oil price check: some rows have no oil price; values were not filled.")
    print("First missing date:", missing_oil_dates["date"].min())
    print("Last missing date:", missing_oil_dates["date"].max())
    print("First 10 dates without an oil price:")
    display(missing_oil_dates.head(10))
    print("First 10 sales rows without an oil price:")
    display(missing_oil_rows[["date", "store_nbr", "family", "sales", "oil_price"]].head(10))

output_path = path + "train_sales_transactions_oil_merged.csv"
train_stores_transactions_oil_merged.to_csv(output_path, index=False)
print("Saved to:", output_path)
```

### Recorded findings and interpretation

- Oil source: 1,218 rows, covering 2013-01-01 through 2017-08-31; 43 existing rows have missing prices; zero duplicated dates.
- Across that full oil date range, 486 calendar dates have no source row. This is a different measure from the 43 missing values in existing rows.
- Missing values in existing oil rows range from 2013-01-01 to 2017-07-04.
- After merging into the sales date range, 928,422 sales-family rows across 521 distinct dates have no oil price; dates range from 2013-01-01 to 2017-08-13.
- The source-range missing-date counts and sales-range merged counts have different scopes; do not directly add or equate them.
- Recorded shape stays 3,000,888 rows, growing from 11 to 12 columns. Missing prices remain missing.

The next stage consumes `train_stores_transactions_oil_merged` directly. No external oil-price cross-check is executed by the current notebook; a historical branch/commit description is not evidence of such a check.

## 8. Holiday/event preparation and merge — notebook section 7

### Match events to stores: three separate joins

Create distinct store locations, then expand national records across all stores with a cross join. Regional records match `locale_name` to store `state`; local records match it to store `city`. The regional/local joins are inner joins, so unmatched names are excluded from those helper tables. Matching is exact; there is no case, spelling, or whitespace normalization.

Concatenate all three helper tables and select the event fields. This intentionally creates multiple event records for some store/date keys before aggregation.

```python
# 7.2 Match holiday/event records to stores according to locale

store_locations = stores[["store_nbr", "city", "state"]].drop_duplicates()

national_events = holidays[holidays["locale"] == "National"].merge(
    store_locations, how="cross"
)

regional_events = holidays[holidays["locale"] == "Regional"].merge(
    store_locations,
    left_on="locale_name",
    right_on="state",
    how="inner"
)

local_events = holidays[holidays["locale"] == "Local"].merge(
    store_locations,
    left_on="locale_name",
    right_on="city",
    how="inner"
)

holiday_store_matches = pd.concat(
    [national_events, regional_events, local_events],
    ignore_index=True,
    sort=False
)

holiday_store_matches = holiday_store_matches[
    [
        "date", "store_nbr", "type", "locale", "locale_name",
        "description", "transferred"
    ]
]

print("National event-store matches:", len(national_events))
print("Regional event-store matches:", len(regional_events))
print("Local event-store matches:", len(local_events))
print("Total matched event-store records:", len(holiday_store_matches))

display(holiday_store_matches.head())
```

### Aggregate to one row per store/date

`combine_event_values` drops nulls, converts values to strings, removes duplicate values, and joins them using ` | `. Grouping creates five `holiday_...` columns and prevents multiple events from multiplying sales rows in the final merge.

`holiday_transferred` is therefore text such as `"False"` or `"True"`, possibly joined values, not a Boolean column. Aggregating fields independently loses the original one-to-one association between an individual event's description/type/status; refer back to source event rows if that relationship matters.

```python
# 7.3 Combine all matching event information for each store/date

def combine_event_values(values):
    values = values.dropna().astype(str).drop_duplicates()
    return " | ".join(values)

holiday_store_daily = (
    holiday_store_matches
    .groupby(["date", "store_nbr"], as_index=False)
    .agg(
        holiday_type=("type", combine_event_values),
        holiday_locale=("locale", combine_event_values),
        holiday_locale_name=("locale_name", combine_event_values),
        holiday_description=("description", combine_event_values),
        holiday_transferred=("transferred", combine_event_values)
    )
)

print("Combined store/date holiday records:", len(holiday_store_daily))
print("Duplicate date/store keys after combining:",
      holiday_store_daily.duplicated(["date", "store_nbr"]).sum())

display(holiday_store_daily.head())
```

### Final merge and effect

Left join the aggregated store/date records to the oil-enriched sales frame. `validate="many_to_one"` enforces unique right-side keys. Five holiday columns are added. Dates/stores without a match retain nulls in those columns.

```python
# 7.4 Merge holiday/event information into the existing merged dataset

rows_before_holidays = len(train_stores_transactions_oil_merged)

train_stores_transactions_oil_holidays_merged = train_stores_transactions_oil_merged.merge(
    holiday_store_daily,
    on=["date", "store_nbr"],
    how="left",
    validate="many_to_one"
)

print("Rows before holiday merge:", rows_before_holidays)
print("Rows after holiday merge:", len(train_stores_transactions_oil_holidays_merged))
print("Columns before holiday merge:", len(train_stores_transactions_oil_merged.columns))
print("Columns after holiday merge:", len(train_stores_transactions_oil_holidays_merged.columns))

display(train_stores_transactions_oil_holidays_merged.head())
```

### Recorded findings and interpretation

- Source events: 350 records: 174 National, 152 Local, 24 Regional. Transferred status: 338 `False`, 12 `True`.
- Expansion/matching produced 9,396 national event/store records, 42 regional, and 512 local: 9,950 total. These are helper-table records over the source event dates, not counts of matched final sales rows.
- Aggregation produced 9,601 distinct store/date records with zero duplicate keys.
- Final frame: **3,000,888 rows × 17 columns**, preserving the base row count.
- 267,597 final sales-family rows had a non-null holiday description; 2,733,291 had none.
- Saved `holiday_transferred` counts: 254,760 rows with text `False`, 12,837 with text `True`, and 2,733,291 nulls. These count repeated sales-family rows, not distinct events.

**Existing behavior:** transferred records are retained and their status is carried into the output. The code does not move an event to another date, pair original/transferred events, exclude original transferred records, or create an approved effective-holiday flag. A missing match means no event matched these join rules; it is not proof about whether a store was closed. This stage does not fill missing transaction or oil values.

### Final export

The final export writes a complete UTF-8 CSV to a unique file in `files/`, then attempts to replace the usual final filename. If Windows denies replacement (for example, an open or read-only existing file), the existing CSV is preserved and the new result stays in a uniquely named `train_sales_transactions_oil_holidays_merged_new_*.csv`. The printed `output_path` identifies the file actually saved. An interrupted or failed CSV write removes its partial temporary file and leaves the existing CSV intact. The original input CSVs are not modified.

```python
# 7.6 Save the final dataset containing sales, stores, transactions, oil, and holidays/events
from pathlib import Path
import os
import tempfile

output_dir = Path(path).resolve()
output_path = str(output_dir / "train_sales_transactions_oil_holidays_merged.csv")
pending_output_path = None

# Finish writing a separate file before attempting to replace the existing CSV.
try:
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="",
        dir=output_dir,
        prefix="train_sales_transactions_oil_holidays_merged_new_",
        suffix=".csv", delete=False
    ) as pending_csv:
        pending_output_path = Path(pending_csv.name)
        train_stores_transactions_oil_holidays_merged.to_csv(pending_csv, index=False)

    try:
        os.replace(pending_output_path, output_path)
    except PermissionError:
        # Keep both files if Windows blocks replacement of the existing CSV.
        output_path = str(pending_output_path)
        print("Could not replace the usual CSV; it may be open or read-only.")
        print("The existing file was preserved. The new result was saved separately.")
except BaseException:
    if pending_output_path is not None:
        pending_output_path.unlink(missing_ok=True)
    raise

print("Final dataset rows:", len(train_stores_transactions_oil_holidays_merged))
print("Final dataset columns:", len(train_stores_transactions_oil_holidays_merged.columns))
print("Saved final merged CSV to:", output_path)
```

## 9. Final schema and output contracts

| Columns | Meaning / source |
| --- | --- |
| `id`, `date`, `store_nbr`, `family`, `sales`, `onpromotion` | Original train columns |
| `city`, `state`, `type`, `cluster` | Store metadata; `type` remains the store type |
| `transactions` | Store-day transaction count; may be missing |
| `oil_price` | Renamed daily oil value; may be missing |
| `holiday_type`, `holiday_locale`, `holiday_locale_name`, `holiday_description`, `holiday_transferred` | Aggregated event strings; may be missing |

Temporary `_merge` columns are not in the final schema. In particular, event `type` becomes `holiday_type` and does not replace store `type`.

| Derived filename under `files/` | DataFrame written |
| --- | --- |
| `train_sales_transactions_merged.csv` | `train_stores_transactions_merged` |
| `train_sales_transactions_oil_merged.csv` | `train_stores_transactions_oil_merged` |
| `train_sales_transactions_oil_holidays_merged.csv` | `train_stores_transactions_oil_holidays_merged` |

All exports use `index=False`. The final-stage permission fallback may produce the alternative filename described above; use its printed path rather than assuming the usual filename was updated. The notebook builds later stages from in-memory DataFrames, not by reading these intermediate exports back. CSV does not preserve pandas datetime/categorical dtypes; parse dates explicitly when reloading. Keep filenames stable unless a task explicitly changes that contract.

## 10. Guidance for the next person or AI

1. Confirm the intended repository and numbered notebook under `Stores_Sales_EDA/notebooks/`. The combined `main.ipynb` is retained as a reference. Another `Project1/notebooks/main.ipynb` exists outside this repository and is a separate copy. Check the full path in VS Code before editing.
2. Inspect the current Git branch, pending edits, and notebook sources. This README is a snapshot; later code or input changes take precedence over its historical numbers. Respect the user's current request when deciding what work to perform.
3. For a clean execution, use a fresh kernel and run cells from top to bottom from the notebook directory. Rerunning only the `_merge` drop cell fails after that column has already been removed. Intermediate exports overwrite derived files; the final export attempts replacement and preserves a separately named result if replacement is denied. Review pending local data before executing exports.
4. Preserve the original sales row grain and investigate any row-count increase. Check store, transaction, oil, and aggregated holiday key uniqueness. Main joins are left joins; the holiday preparation's inner/cross joins have a different purpose.
5. Keep the `train_stores...` variable names consistent. Preserve missing transactions/oil values unless a requested task establishes and verifies a different policy. Never infer zero transactions solely from a missing record.
6. Use `train_stores_transactions_oil_holidays_merged` as the next in-memory dataset after running the pipeline. If starting from its CSV, load it from `files/` with explicit date parsing and inspect types/nulls.
7. Future work could investigate missing-value policies, transferred-holiday semantics, stronger oil-merge validation, additional plots, or forecasting. Part 2 already contains distribution and trend plots; review those sources before adding duplicates. Date-based model validation and leakage handling will need explicit design before modeling.
8. Keep source datasets, derived CSVs, and saved notebook outputs out of new publication commits. Data belongs in the local ignored `files/` directory; obtain the original input CSVs separately before running the notebook. The publication history excludes the five CSVs previously tracked only in local commits. Their original Git objects and local files remain preserved. The published notebook omits execution counts and outputs; the existing local notebook retains its saved results.
9. When changing behavior, update this README and rerun relevant checks. Record which counts were freshly measured and which remain saved historical evidence. Notebook outputs are not proof of a current successful run.

## 11. Historical handoff review before the export fix

On 2026-10-28, the checkout was switched to local `main` and the saved notebook was preserved. This README was generated from the actual notebook source cells for every merge and the relevant preparation/export code. Python syntax and the completeness of merge-call coverage were checked without executing data transformations or exports. Only `README.md` was edited by this documentation work; notebook content matches the pre-switch backup. The five input CSVs retain their sizes and modification times from the earlier merge snapshot. The derived transactions and oil CSV metadata changed since that snapshot; this task did not write them, and their current contents were not independently verified. No GitHub push or fresh full-data run was performed by this task.

## 12. Final-export permission fix — 2026-10-28

Live file-access checks found that the `files/` directory accepted a temporary write, while opening the existing final CSV for writing raised `PermissionError`. The specific process or file permission responsible was not identified. Section 7.6 now handles denied replacement by retaining the completed export under a unique filename and reporting that path. Closing the program using the original CSV or resolving its file-specific permissions allows a later export to replace the usual filename. Earlier intermediate export cells retain their existing behavior.

Regression checks use small DataFrames and isolated temporary folders, including a real Windows file lock, normal replacement, and cleanup after a failed write. These checks do not execute the full notebook or overwrite the real datasets. Run them from the repository root with `python -m unittest discover -s tests -v` in an environment containing pandas.

## 13. Detailed merge diagrams — 2026-10-28

See [diagram guide and evidence](docs/diagrams/README.md), [full pipeline](docs/diagrams/merge-pipeline-detailed.svg), and [transactions versus sales detail](docs/diagrams/transactions-sales-detail.svg). PNG previews and editable Graphviz sources are included in the same folder.

A fresh read-only transaction join found **zero source records with transactions equal to zero**, **3,248 sales rows with missing transactions and positive sales**, and **696,594 sales rows with positive store-day transactions but zero product-family sales**. Missing transactions are unknown (`NaN`), not recorded zeros. The transaction diagram includes the full six-way split and distinguishes sales-family rows from store-day measures. Other pipeline counts remain labeled as saved notebook evidence. No data files or notebook cells were modified to produce these diagrams.

## 14. GitHub publication preparation — 2026-10-29

The existing worktree now includes Part 2 code for the original sales distribution, percentages in 0–500 sales bins, a zoomed distribution and `log1p` view, zero/positive sales counts, histogram-bin inspection, and daily/monthly sales trends. Those notebook sources were preserved as found. Publication preparation did not run the full notebook or regenerate data exports.

The old local commits included a 121,800,373-byte `train.csv`, exceeding GitHub's 100 MiB file limit and conflicting with this repository's existing data exclusion policy. Only unpublished commits were rebuilt; existing remote commits, including Hamza's `5d7caba`, were left unchanged. Each rebuilt commit retains its original author, committer, dates, message, and merge-parent ordering, with dataset paths and saved notebook outputs excluded from its tree.

| Original local commit | Publication counterpart | Meaning |
| --- | --- | --- |
| `e9686c5` | `6e890a4` | Initial stores-merge work |
| `e7be7d9` | `4bceede` | Updated stores merge |
| `5d7caba` | `5d7caba` | Hamza's already-published branch commit, unchanged |
| `5f41a91` | `18ba825` | Merge of both histories, preserving notebook integration |

The original local main remains recoverable on `codex/backup-main-before-github-20261029-184459` and in a private Git bundle outside the repository. No local dataset was removed. The four final-export regression tests passed on Windows, including denied replacement and recovery after a real file lock; all 51 code cells in the 119-cell notebook parsed successfully. These checks do not establish a fresh full-data pipeline run.

## Notebook presentation and additional EDA

Part 1 now includes contributor introductions, consistent HTML findings tables, and explanations of store, transaction, oil, and holiday joins. Part 2 includes graph findings and an overall summary, an interactive store histogram, zero-sales heatmaps by family and month, and promotion comparisons. The exported heatmap is in `docs/PART_2_PLOTS/heat_map.pdf`. Findings describe saved results; publication checks do not constitute a fresh full-pipeline run. Notebook outputs remain available locally and are omitted from the GitHub notebook.

## Four-part notebook workflow

The original `notebooks/main.ipynb` is preserved. Use these notebooks for separate stages:

1. `notebooks/01_data_merging.ipynb`: original merges; run from `notebooks/`; produces the existing final merged CSV in `files/`.
2. `notebooks/02_eda_before_cleaning.ipynb`: all original-data EDA, including the old "Part 3: Remaining EDA" section and moving averages; loads the merged CSV in a fresh kernel.
3. `notebooks/03_data_cleaning.ipynb`: existing cleaning work plus independent setup and atomic checkpoint export. Existing `df.clean` typo and duplicated misspelled aggregation are corrected only in this split copy. Sections 15.4–15.14 (Muhammad Tahir Hussain) complete the cleaning and validation before the checkpoint export.
4. `notebooks/04_eda_after_cleaning.ipynb`: loads the Part 3 checkpoint and reports remaining missing values. Sections 16.1–16.16 (Muhammad Tahir Hussain) add the comparison with the original data, Pydantic re-validation, post-cleaning plots and findings.

Parts 2-4 support launching from the repository root or `notebooks/`. Run each notebook top-to-bottom in its own kernel. They do not rely on another notebook's in-memory variables. Part 3 exports `files/preparation_checkpoint.pkl`; only load your own trusted pickle. The entire `files/` directory remains ignored by Git. Re-run Part 3's final export after changes to refresh Part 4; the checkpoint is not automatically updated. Saved output restoration does not establish a fresh complete run. Original `main.ipynb` remains unchanged on disk; GitHub publication omits outputs as before.

## Current handoff: completed updates and execution order — 2026-11-02

### Completed updates

- Renamed merged DataFrame variables from `train_sales...` to `train_stores...`, while retaining export filenames for compatibility.
- Preserved and integrated the team contributions: Usman Ahmad (stores), Muhammad Anas Alam (transactions), Muhammad Tahir Hussain (oil), and Hamza Noor (holidays/events).
- Added full-name introductions, consistent HTML findings tables, beginner explanations of joins and counts, individual graph findings, and an overall original-sales summary. Fixed HTML indentation that caused the Part 2 table to display as code.
- Expanded EDA with a keyboard-controlled store histogram, zero-sales heatmaps, promotion comparisons, holiday-relative sales, family distributions, weekday/seasonal profiles, sales-versus-transactions and oil analyses, group-specific extreme-value inspection, and 7-/30-day moving averages.
- Preserved the detailed merge diagrams and exported heatmap PDF. Numeric findings are historical unless explicitly identified as a fresh check.
- Repaired Seaborn 0.13.2 in the local `ml` Conda environment; its import and a histogram smoke check passed. NumPy, pandas, Matplotlib, Pydantic, ipywidgets, ipykernel and scikit-learn imported successfully. This describes the checked local environment, not a pinned installation specification.
- Created four separate notebooks in commit `c37dfd7`, preserving original merge and EDA code. The old “Part 3: Remaining EDA” belongs to pre-cleaning exploration and is now included in notebook 02. The combined notebook was not overwritten.
- In notebook 03 only, corrected `df.clean` to `df_clean` and removed the duplicate aggregation using the nonexistent `transaction_missing` column. Added independent setup and an atomic local checkpoint export.
- Notebook 04 was a starter for post-cleaning EDA at this point. The analysis was added on 2026-11-04 (see the last section).

### Run order and data handoff

| Stage | Notebook | Input | Output / next action |
| --- | --- | --- | --- |
| 1 | [01_data_merging.ipynb](notebooks/01_data_merging.ipynb) | Five original CSVs in `files/` | Final merged CSV, plus existing intermediate exports |
| 2 | [02_eda_before_cleaning.ipynb](notebooks/02_eda_before_cleaning.ipynb) | Final merged CSV | Original-data EDA; no cleaned artifact |
| 3 | [03_data_cleaning.ipynb](notebooks/03_data_cleaning.ipynb) | Final merged CSV | Timestamped CSV backup, `df_clean`, then `files/preparation_checkpoint.pkl` |
| 4 | [04_eda_after_cleaning.ipynb](notebooks/04_eda_after_cleaning.ipynb) | Trusted local preparation checkpoint | Missing-value report and space for post-cleaning EDA |

Select the `ml` kernel. Run Part 1 from `notebooks/`; Parts 2–4 support either the repository root or `notebooks/`. Start each notebook with a fresh kernel and execute top-to-bottom. Notebook 03 does not need Part 2's in-memory variables. Notebook 04 does not need Part 3's kernel, but DOES need its exported checkpoint.

If Part 1 reports a permission fallback filename, resolve the lock and regenerate the standard file or explicitly choose the reported file in the next notebook. The loaders currently use the standard filename and must not silently read an older export. Re-running the initial copy cell in Part 3 resets `df_clean`; re-running its final export refreshes Part 4's checkpoint. Existing checkpoints may represent unfinished cleaning. Pickle is only for trusted local data.

### Next work: one small transformation, then validation

The user currently wants whole-dataset cleaning followed by EDA, with NO train/validation/test split at this stage. Preserve the original merged data. Do not implement all steps at once: provide one small block, validate its output, and proceed. Code discussed in chat is not necessarily saved or executed; inspect notebook 03 before continuing.

1. **Transactions — retain original missingness.** The saved notebook already adds `transactions_missing` and summarizes missing records at store/date level. A read-only check of the local merged CSV found 7,448 missing store-days: 7,330 with zero total sales and 118 with positive total sales. These correspond to 241,890 and 3,894 family-level rows. The latter include 3,248 positive-sales rows and 646 zero-sales family rows on otherwise active store-days.
2. **Transactions — proposed zero fill.** For missing counts only, set transactions to zero when the TOTAL sales of the entire store/date are zero. This is an explicit preparation assumption, not proof of store closure. Do not infer pre-opening periods or delete rows solely from missing transactions. Validate that only eligible cells change and known counts remain identical.
3. **Transactions — proposed positive-sales estimate.** From store-days with known transactions and positive total sales, calculate transactions / total_sales. Take the median ratio by store and weekday; estimate missing positive-sales store-days as total_sales times that ratio, rounded to a non-negative whole number. Assign the same count to every family row for that store/date. Stop and investigate groups without usable ratios. Preserve `transactions_missing`. Expected remaining missing count after both fills is zero only if every missing group has a usable estimate.
4. **Transactions — validation.** Check finite, non-negative, whole-number counts, no remaining NaN, unchanged known counts and agreement across each store/date. The simplified Pydantic check discussed validates finite non-negative numbers only; add a separate whole-number check if using that simplified version. Sales-derived transaction estimates cannot independently establish the sales-transactions relationship.
5. **Oil prices.** Add an original-missingness flag. Verify one known price per date, build a daily date index, and forward-fill from earlier known prices. A seven-calendar-day maximum gap was proposed, not established as a universal market rule. Retain leading gaps and unresolved longer gaps for review. Preserve known values, map back by date, and report missing dates separately from affected family rows. Do not use future-looking interpolation for later forecasting.
6. **Holiday flags.** Design flags for national/regional/local holidays, events and Work Day records. No matched event may be represented as zero for event flags, but it does not prove a business was open. A transferred-away event is not an active holiday at its original date; another event on that date can still apply. Work Day is not a holiday. Aggregated pipe-separated type/locale/transferred strings can lose event-level associations: derive accurate flags from original event records and store applicability before aggregation. Preserve the existing descriptive columns until comparisons pass.
7. **Zero sales and outliers.** Preserve observed zeros and genuine peaks. Investigate extremes within store-family groups; do not delete all IQR-flagged values. Test `log1p(sales)` as an additional column without overwriting sales. Optional 99.9th-percentile group capping is a proposal requiring justification and a before/after report, not an automatic rule. Event-window flags, including the proposed earthquake window, need an explicitly documented definition.
8. **Categoricals and dates.** Keep store/family/location/type/cluster labels meaningful. Numeric identifier codes should not imply order. Add weekday, month, weekend and proposed payday indicators after date checks. No categorical mode fill is currently necessary according to the original checks. Encoding choices depend on the eventual model; integer codes or pandas category dtype are not universally interchangeable across estimators.
9. **Checkpoint and post-cleaning EDA.** Export only after validating each applied step. In Part 4 compare original/cleaned row counts, keys, dtypes, missingness, zeros, unchanged observed values, distributions and time patterns. Separate imputed from observed transaction values. Explain remaining gaps and assumptions, and record what was actually changed. Do not label the preparation complete merely because a file exists.
10. **Separate modeling project later.** Preserve original data and reproducible rules. Define chronological training/validation/test periods there; fit ratios, clipping thresholds, encoders and scalers using training data only. Same-day transactions are generally unavailable for future forecasts. Lags and rolling features must respect the forecast origin/horizon; for a fixed 16-day horizon, ensure features never use targets from inside that horizon. Descriptive rolling averages including the current day's sales must not be reused unchanged as predictive features.

### Verification and preservation evidence

For the split on 2026-11-02, all four notebooks passed notebook-schema and Python-syntax validation. Original Part 1 and Part 2 code sources were compared and preserved. Independent-namespace tests on temporary synthetic data passed for the Part 2 loader, Part 3 backup/flag/checkpoint flow, and Part 4 checkpoint load. Four existing final-export regression tests passed. These are structural and isolated checks; the complete real-data pipeline and every plot were NOT rerun.

Original notebook backups are stored privately outside the repository. Data, CSV backups, checkpoints and editor settings are not published. GitHub notebook copies omit saved outputs/execution counts, while local copies retain historical outputs. Consequently a local notebook can appear modified even when its source matches GitHub. Preserve genuine source changes too; do not blindly discard a modified notebook. The combined main notebook and numbered copies do not synchronize automatically.

### Publication milestones

| Commit | Update |
| --- | --- |
| `e95456b` | Dataset-free publication, EDA/handoff and export regression coverage |
| `dff0b42` | Merge findings, expanded notebook presentation and heatmap PDF |
| `28e5dc5` | New Year's Day business-insight Markdown |
| `b1ef401` | Expanded family/time EDA and moving averages; pulled with local outputs preserved |
| `c37dfd7` | Four-part notebook split and checkpoint workflow |

Historical sections above retain older verification results and merge code for context. The current workflow and status in this section supersede older cell counts and instructions that treated main.ipynb as the sole editing target.

## Data cleaning and post-cleaning EDA — 2026-11-04

Branch: `Muhammad-Tahir-Hussain`. Author of the new sections: Muhammad Tahir Hussain. The branch first merged `main` to get the four-part workflow; the branch's own `notebooks/main.ipynb` was kept unchanged in that merge. All existing cells in notebooks 03 and 04 are unchanged; new cells were only inserted (03: before "Save the current preparation checkpoint"; 04: under its existing headings). The code is written step by step without user-defined functions; Pydantic models are small classes.

### Notebook 03 — cleaning steps

| Section | Step | Rule | Validation |
| --- | --- | --- | --- |
| 15.4 | Plan | Table of all steps | – |
| 15.5 | Quality checks | No duplicate date/store/family keys or ids; no negative `sales`/`onpromotion` | `assert` |
| 15.6 | Transactions = 0 | Missing transactions on store-days whose total sales are 0 | Only those cells change; known counts identical |
| 15.7 | Transactions estimate | Missing transactions on positive-sales store-days = total sales × median(transactions / sales) for that store and weekday; rounded, at least 1; store median as fallback. New column `transactions_fill_method` (`observed`, `zero_sales_store_day`, `ratio_estimate`) | No NaN left; known counts identical |
| 15.8 | Pydantic | `StoreDayTransactions`: whole number ≥ 0 per store-day; one value per store-day; stored as `int64` | 90,936 store-days, 0 errors |
| 15.9 | Oil | `oil_price_missing` flag; daily calendar; forward fill up to 7 days (no future values); Pydantic `OilDay`; 15.9.2 gives the first date (2013-01-01, no earlier price) the next known price (2013-01-02, 93.14) | Known prices identical; no missing oil price left |
| 15.10 | Holiday flags | From the original holiday rows: transferred-away records removed; `Holiday`/`Transfer`/`Additional`/`Bridge` = holiday; `Event`; `Work Day` is not a holiday. National → all stores, Regional → state, Local → city. Columns `is_holiday`, `is_national_holiday`, `is_regional_holiday`, `is_local_holiday`, `is_event`, `is_work_day`. Empty holiday text columns then filled with `"No Event"` | Row count unchanged; flags only where Part 1 found an event; transferred-only days have no flag |
| 15.11 | Sales | Zeros kept; `sales_log1p`; `sales_extreme_flag` (log IQR, Q3 + 3×IQR within store/family, quartiles from days with sales); `is_earthquake_period` from the "Terremoto Manabi" records | `sales` identical to original |
| 15.12 | Date features | `year`, `month`, `day`, `day_of_week`, `day_name`, `week_of_year`, `quarter`, `is_weekend`, `is_payday` (15th and month end) | Range checks |
| 15.13 | Dtypes | `family`, `city`, `state`, `type`, `cluster`, `day_name`, `transactions_fill_method` → category; helper `store_day_total_sales` dropped | Memory 2,127 MB → 1,135 MB |
| 15.14 | Final Pydantic | `CleanSalesRow` on a 100,000-row random sample + pandas checks on all rows | 0 errors |

### Notebook 04 — post-cleaning EDA

16.1 loads the original merged CSV; 16.2 runs 11 yes/no integrity checks (rows, order, keys, unchanged sales/promotions/known transactions/known oil, missing flags); 16.3 compares missing values; 16.4 re-validates the checkpoint with Pydantic; 16.5 summarises observed versus filled transactions; 16.6–16.15 plot sales vs `sales_log1p`, observed vs filled transactions, filled oil prices, daily totals, holiday/event effects, weekday/weekend/payday, monthly pattern per year, the earthquake period, extreme flags by family and a store-day correlation heatmap (observed transactions only); 16.16 records the findings.

### Fresh results (full run on 2026-11-04 with the original Kaggle CSVs)

| Measure | Before | After |
| --- | --- | --- |
| Shape | 3,000,888 × 17 | 3,000,888 × 38 |
| Missing `transactions` | 245,784 | 0 (241,890 rows / 7,330 store-days set to 0; 3,894 rows / 118 store-days estimated) |
| Missing `oil_price` | 928,422 | 0 (520 dates forward-filled; 2013-01-01 filled with the next known price) |
| Missing holiday text | 2,733,291 per column | 0 (`"No Event"`) |
| Extreme-sales flags | – | 3,373 rows (0.11%), none removed |

Main findings: `sales` skewness 7.36 → `sales_log1p` 0.41; 31.3% of rows are zero sales; weekend store-days sell about 39% more; payday only about 1% more; national-holiday store-days average 15,928 versus 12,619 on normal days; the earthquake period averaged 17% higher daily sales than the 30 days before; sales–transactions correlation 0.84 on observed store-days.

### Run order

1. Put the five Kaggle CSVs in `files/`.
2. Run `01_data_merging.ipynb` from `notebooks/` (about 1 minute).
3. Run `03_data_cleaning.ipynb` top to bottom (about 1 minute). It writes a CSV backup to `files/backups/` and `files/preparation_checkpoint.pkl`.
4. Run `04_eda_after_cleaning.ipynb` top to bottom.

Requirements: pandas, NumPy, matplotlib, seaborn, Pydantic v2, Jupyter. Checked with Python 3.13, pandas 2.3.2, Pydantic 2.13.5.

### Limits and notes

- Estimated transactions are derived from sales; use `transactions_fill_method == "observed"` when studying the sales–transactions relationship.
- Zero transactions on zero-sales store-days is a cleaning assumption, not proof of closure.
- Ratios and outlier limits use the whole dataset (EDA only); a future model must fit them on its training period.
- Notebooks are committed without outputs, as before. The intro text of notebook 03 still describes the earlier state; section 15.4 explains this.
- `tests/test_final_export.py` (from `main`) reads the final-export cell from `notebooks/main.ipynb`. The branch's older `main.ipynb` does not contain that cell, so the 4 tests error on this branch, with or without these changes.

## Feature engineering and model-ready data — 2026-11-04

New notebook [`notebooks/05_feature_engineering.ipynb`](notebooks/05_feature_engineering.ipynb) (Muhammad Tahir Hussain, sections 17.1–17.14). Input: `files/preparation_checkpoint.pkl` from Part 3. **No train/validation/test split and no scaling** are done here; both belong to the modelling step and must use the training period only.

| Section | Features / action |
| --- | --- |
| 17.2 | Checks that all 1,782 store/family series have all 1,684 dates before lagging |
| 17.3 | `sales_lag_16/21/28/364`, `sales_rolling_mean_7/14/28`, `sales_rolling_std_7` on `sales_log1p`, all at least 16 days old (the Kaggle forecast horizon), so no future values leak |
| 17.4 | `transactions_lag_16` (log); same-day `transactions` is removed because it is unknown when forecasting |
| 17.5 | `onpromotion_log1p`, `has_promotion` |
| 17.6 | `oil_price_change_7` |
| 17.7 | `is_day_before_holiday`, `is_day_after_holiday` |
| 17.8 | `month_sin/cos`, `day_of_week_sin/cos`, `days_to_christmas`, `is_month_start`, `is_month_end`, `day_of_year` |
| 17.9 | `store_open` (from each store's first sales date; 8 stores opened later, 222,057 rows before opening) |
| 17.10 | Categorical encoding: one-hot `store_type_A–E` and 33 `family_*` columns; number codes `family_code`, `city_code`, `state_code`, `cluster_code` (mapping saved to `files/category_code_mapping.csv`) |
| 17.11 | Removed leakage/non-feature columns: `transactions`, `transactions_missing`, `transactions_fill_method`, `sales_extreme_flag`, the 5 holiday text columns, `city`, `state`, `cluster`, `day_name` |
| 17.12 | `sales_lag_364` empty values → `-1` plus `sales_lag_364_missing`; the first 43 days (2013-01-01 to 2013-02-12, 76,626 rows) without full history are removed. |
| 17.13 | Pydantic `ModelRow` on a 100,000-row sample (0 errors) + pandas checks on all rows: no NaN, no infinity, all features numeric, ids unique, sales unchanged |
| 17.14 | Saves `files/model_ready_data.pkl`, `files/feature_columns.txt` |

Fresh result: **2,924,262 rows × 89 columns** = `id`, `date`, targets `sales` and `sales_log1p`, and **85 numeric features**; about 778 MB in memory. Run after Part 3 (about 30 seconds).

### Step explanations

Every new step in notebooks 03, 04 and 05 now has a detailed beginner-friendly explanation in the same inline HTML/CSS card style as notebook 02: a blue card before the code (what, why, how, with tables, formulas and examples) and a green "Result" card after it with the numbers from the 2026-11-04 run. The code cells are unchanged.

## Interactive EDA website (Streamlit) — 2026-11-05

Branch: `streamlit-eda-app`. A seven-page Streamlit site that presents the whole project: raw data, ETL and cleaning, validation, EDA and features.

| Page | What it shows |
| --- | --- |
| Overview | Animated hero (sales line drawn over five years, counters), the data grain, the five source files, key findings |
| The raw data | One view per CSV before cleaning: column dictionary ("what it is / what it tells us"), facts, and interactive charts (log/linear sales histogram, family ranking, store treemap, missing-transaction heatmap, oil gaps, holiday timeline, transferred-holiday pairs) |
| ETL & cleaning | Animated join pipeline with row counts, join checks, missing values before/after, the cleaning ledger, filled transactions and oil, holiday flags |
| Validation | 11 integrity checks, the four Pydantic models with field rules and results, a column coverage matrix, a live re-run button and a "try to break it" form |
| Explore sales | Ten chapters: time series with click-to-explain, weekday × month rhythm, holidays (lift per holiday, Christmas countdown), families (seasonal index), stores, promotions, oil, earthquake, distributions/outliers, correlations |
| Chart studio | Any table, any x/y/colour, chart type, aggregation, log axes, trend line, filters; click a point to compare it with its neighbours; download the data behind the chart |
| Features | The no-leakage rule, feature groups, correlation of every feature with the target, encoding |

Every chart has hover details and a caption underneath (figure number, chart type, what it shows, how to read it). Clicking a point on the time series opens a summary of that day: value, change against the 7 days before and after and against nearby same weekdays, and the likely reasons ranked from the data (holiday or event names, weekday, closed or not-yet-open stores, promotions, transactions, filled values, oil, payday, earthquake).

### Run locally

```bash
pip install -r requirements.txt
python app/prepare_data.py   # only needed after re-running notebooks 01, 03 and 05
streamlit run app/streamlit_app.py
```

`app/prepare_data.py` reads the git-ignored files in `files/` (Kaggle CSVs, notebook outputs) and writes `app/data/` (about 5 MB): aggregates per day, store-day, family-day and store-family, the small stores/oil/holiday tables, two 150,000-row random samples (5%) for distribution charts, real Pydantic validation results and feature correlations. The app only reads `app/data/`, so it runs without the raw data.

### Deploy on Streamlit Community Cloud

1. Sign in at share.streamlit.io with a GitHub account that has access to this repository.
2. Create app → repository `USMANNATT/Stores_Sales_EDA`, branch `streamlit-eda-app`, main file `app/streamlit_app.py`, Python 3.12.
3. Under App settings → General → custom subdomain, choose e.g. `stores-sales-eda` → `https://stores-sales-eda.streamlit.app`.

Design: Instrument Serif (headings), Geist (text) and Geist Mono (numbers) on a paper-toned palette (persimmon, deep teal, ochre, moss). Motion is CSS only (staggered reveals, drawn SVG line, counters) and respects reduced-motion settings.

## Website update — two dashboards (2026-11-05)

The Streamlit site now has a first page that summarises the project with a GSAP animation of the six steps, a **technical dashboard** and a **store manager dashboard** (my store, product calendar, insights and actions). The manager pages follow the team's prototype but use real data for all 54 stores instead of dummy numbers; suggested orders exclude stock on hand because the data has no stock counts. The live site runs from `MuhammadTahirHussain-Official/PAI-Sales-DataAnalysis` at https://pai-sales-eda.streamlit.app/. To rebuild the data, run `python app/prepare_data.py` after notebooks 01, 03 and 05.

The site now opens on an animated welcome page with two ways in. Technical users start at the project summary and follow numbered steps; the final clean data can be downloaded from the summary and the merging and cleaning pages (files hosted in the public website repository).
