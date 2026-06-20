# ETL Sales Pipeline

Demonstrates a full Extract → Transform → Load pipeline on intentionally messy sales data.

## Structure

```
etl_pipeline/
├── pipeline.py           # Main ETL
├── generate_sample.py    # Generates messy raw data
├── requirements.txt
├── data/
│   ├── raw/              # Input (sales_raw.csv)
│   └── processed/        # Output (sales_clean.csv)
└── reports/
    └── summary.xlsx      # 4-sheet Excel report
```

## Setup & Run

```bash
pip install -r requirements.txt
python generate_sample.py   # create raw data
python pipeline.py          # run ETL
```

## Data Quality Issues Handled

| Issue | Fix |
|---|---|
| Mixed date formats | Parsed with 7 format patterns |
| Price as `"$999.00"` string | Strip `$`, cast to float |
| Discount as percentage (50 vs 0.5) | Divide by 100 if > 1 |
| Null values | Median (numeric), mode (categorical) |
| Duplicate rows | `drop_duplicates()` |
| Invalid discounts (< 0 or > 1) | Row removed |
| Negative revenue | Row removed |

## Output

- `data/processed/sales_clean.csv` — clean, typed, validated rows
- `reports/summary.xlsx` — Overview / By Product / By Month / Data Quality Report sheets
