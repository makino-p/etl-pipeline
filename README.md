# etl-pipeline

> Production-style ETL data pipeline built with Python · Pandas · OpenPyXL

Demonstrates a complete **Extract → Transform → Load** workflow on intentionally messy sales data — the kind of real-world data quality issues found in CRM exports, legacy databases, and scraped datasets. Raw input: 550 rows with mixed date formats, null values, duplicates, type errors, and invalid discounts. Clean output: 496 validated rows + multi-sheet Excel business report.

---

## Skills Demonstrated

`Python` `ETL` `Pandas` `Data Cleaning` `Data Mining` `Data Extraction` `Automation` `CSV` `Excel (openpyxl)` `Data Validation` `Data Transformation` `Reporting`

---

## Pipeline Architecture

```
data/raw/sales_raw.csv
        │
        ▼
  ┌─────────────┐
  │   EXTRACT   │  Read CSV as strings (preserve dirty data)
  └──────┬──────┘
         │  550 rows
         ▼
  ┌─────────────┐
  │  TRANSFORM  │
  │  ─────────  │  Fix types (price "$x.xx" → float)
  │  Type fix   │  Parse 6 mixed date formats → YYYY-MM-DD
  │  Dates      │  Drop 46 exact duplicate rows
  │  Dedup      │  Impute 82 nulls (median / mode)
  │  Nulls      │  Remove 8 invalid discounts
  │  Validate   │  Calculate revenue = qty × price × (1 - discount)
  └──────┬──────┘
         │  496 rows
         ▼
  ┌─────────────┐
  │    LOAD     │  CSV → data/processed/sales_clean.csv
  │             │  Excel → reports/summary.xlsx (4 sheets)
  └─────────────┘
```

---

## Data Quality Issues Handled

| Issue | Example | Fix Applied |
|---|---|---|
| Mixed date formats | `06/15/2023`, `June 15, 2023`, `15-06-2023` | Parsed with 7 format patterns |
| Price as string | `"$999.00"` | Strip `$`, cast to float |
| Discount as percentage | `50` instead of `0.50` | Divide by 100 if > 1 |
| Null numeric values | Missing price, quantity, discount | Fill with column median |
| Null categorical values | Missing product, region | Fill with column mode |
| Duplicate rows | Exact row copies | `drop_duplicates()` |
| Out-of-range discounts | Negative or > 100% | Row removed |
| Invalid quantity | `5.1` (float) | Round to nearest int |

---

## Tech Stack

| Library | Purpose |
|---|---|
| `pandas` | DataFrame operations — cleaning, groupby aggregations |
| `numpy` | Median/null handling |
| `openpyxl` | Multi-sheet Excel report generation |

---

## Quick Start

```bash
git clone https://github.com/makino-p/etl-pipeline.git
cd etl-pipeline
pip install -r requirements.txt
python generate_sample.py   # generates data/raw/sales_raw.csv
python pipeline.py          # runs full ETL
```

---

## Output

```
=======================================================
  ETL PIPELINE START
=======================================================

[EXTRACT] Reading sales_raw.csv
[EXTRACT]   Rows: 550  |  Columns: ['order_id', 'date', 'product', ...]

[TRANSFORM] Fixing column types
[TRANSFORM] Parsing mixed date formats
[TRANSFORM] Removed duplicates  (550 → 504 rows, -46 removed)
[TRANSFORM] Imputing nulls
[TRANSFORM]   price: filled 20 nulls with median=114.43
[TRANSFORM]   quantity: filled 15 nulls with median=11.0
[TRANSFORM]   discount: filled 25 nulls with median=0.17
[TRANSFORM] Removed rows with discount outside [0,1]  (504 → 496 rows, -8 removed)
[TRANSFORM] Calculating revenue = quantity × price × (1 - discount)
[TRANSFORM] Transform complete. Final rows: 496

[LOAD] Clean CSV → data/processed/sales_clean.csv
[LOAD] Excel report → reports/summary.xlsx

=======================================================
  PIPELINE SUMMARY
=======================================================
  Total Orders              496
  Total Revenue             $1,180,138.63
  Avg Order Value           $2,379.31
  Unique Customers          145
  Unique Products           8
  Date Range               2023-01-01 → 2023-12-31

  TOP 5 PRODUCTS BY REVENUE:
  Laptop         $553,415.41  (58 orders)
  Monitor        $274,691.35  (87 orders)
  Desk Chair     $162,939.23  (59 orders)
  Headset        $ 64,852.86  (54 orders)
  Keyboard       $ 42,406.98  (57 orders)

  DATA QUALITY:
  Raw rows ingested                550
  Duplicate rows removed           46
  Nulls imputed                    82
  Invalid discount removed         8
  Clean rows output                496
=======================================================
```

### Excel Report Sheets

| Sheet | Contents |
|---|---|
| **Overview** | Total orders, revenue, avg order value, date range |
| **By Product** | Revenue, order count, avg price per product |
| **By Month** | Revenue and orders aggregated by month |
| **Data Quality Report** | Row counts at each cleaning step |

---

## Project Structure

```
etl-pipeline/
├── pipeline.py             # Main ETL — extract(), transform(), load()
├── generate_sample.py      # Generates 550-row messy sample CSV
├── requirements.txt
├── README.md
├── data/
│   ├── raw/                # Input (sales_raw.csv)
│   └── processed/          # Output (sales_clean.csv)
└── reports/
    └── summary.xlsx        # 4-sheet Excel business report
```

---

## Extending This Project

Ideas for production-grade enhancements:

- **Database load** — write clean rows to PostgreSQL/MySQL with SQLAlchemy instead of CSV
- **Airflow DAG** — wrap each stage as an Airflow task for scheduled, observable runs
- **API source** — replace CSV input with data pulled from a REST API (requests + pagination)
- **Great Expectations** — add data quality assertions with automated test suite
- **Docker** — containerize pipeline for portable deployment
- **Incremental load** — track last-processed timestamp and process only new rows
- **Scrapy spider** — feed pipeline directly from a web crawler output

---

## License

MIT
