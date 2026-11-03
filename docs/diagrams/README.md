# Merge diagrams and evidence

Reviewed 2026-10-28.

- [Detailed merge pipeline (SVG)](merge-pipeline-detailed.svg)
- [Detailed merge pipeline (PNG)](merge-pipeline-detailed.png)
- [Transactions versus sales (SVG)](transactions-sales-detail.svg)
- [Transactions versus sales (PNG)](transactions-sales-detail.png)

The `.dot` files are editable Graphviz diagram sources. SVG versions retain readable text when zoomed.

## Evidence and meanings

The transaction/sales combinations were recalculated read-only from the current `files/train.csv` and `files/transactions.csv`, joining in 250,000-row chunks on `date` and `store_nbr`, with `validate="many_to_one"`. No notebook cells, input CSVs, or derived CSVs were changed by that check. Counts represent sales-family rows rather than unique store-days. No transaction value in the source was zero or negative.

| Transactions | Sales | Sales-family rows | Meaning |
| --- | --- | ---: | --- |
| Missing (`NaN`) | Zero | 242,536 | No family sales; store-day transactions unknown |
| Missing (`NaN`) | Positive | 3,248 | Family sales occurred, but the store-day transaction record is absent |
| Recorded zero | Zero | 0 | Not observed |
| Recorded zero | Positive | 0 | Not observed |
| Positive | Zero | 696,594 | Store-day activity exists, but this family has zero sales |
| Positive | Positive | 2,058,510 | Both measures are positive at their respective levels |

The six categories sum to 3,000,888 rows. Missing transaction records must not be described as recorded zero transactions. Positive transactions with zero family sales are compatible with activity in other families. The existing workflow retains unknown transaction values as `NaN`.

All other findings shown in the pipeline, including Store 52/Store 10 examples, oil missingness, and holiday aggregation/matching counts, are recorded notebook evidence rather than freshly recomputed results in this diagram task. The full pipeline and exports were not executed. Source-range oil date counts differ in scope from sales-range missing-price counts. Holiday helper-record counts differ from final sales-row counts.

## Pipeline and ownership

1. Usman: left join stores by `store_nbr`; validate many-to-one, inspect and remove `_merge`; 6 to 10 columns.
2. Anas: left join transactions by `date`, `store_nbr`; validate many-to-one; 10 to 11 columns; investigate source coverage and missing values.
3. Muhammad Tahir Hussain: prepare and rename oil price, left join by `date`; 11 to 12 columns; retain missing prices. Current oil merge has no validation argument, and row-count differences only produce a warning.
4. Hamza Noor: match national/regional/local events to stores, concatenate, aggregate per store/date, then validated left join; 12 to 17 columns. Text aggregation prevents row multiplication but loses individual event-field associations. Transferred status is retained without date rescheduling.
5. Final export: complete the separate CSV first, then replace the conventional filename; permission denial retains both the original and uniquely named new result, while write failure removes the partial file.

This document describes existing behavior and measured findings; it does not introduce new cleaning or imputation rules.
