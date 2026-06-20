"""
ETL pipeline — messy sales CSV → clean data + Excel reports.
"""

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAW_PATH = Path(__file__).parent / "data" / "raw" / "sales_raw.csv"
CLEAN_PATH = Path(__file__).parent / "data" / "processed" / "sales_clean.csv"
REPORT_PATH = Path(__file__).parent / "reports" / "summary.xlsx"


# ── helpers ──────────────────────────────────────────────────────────────────

def log(step, msg, before=None, after=None):
    tag = f"[{step}]"
    if before is not None and after is not None:
        diff = before - after
        print(f"{tag} {msg}  ({before} → {after} rows, -{diff} removed)")
    else:
        print(f"{tag} {msg}")


def parse_date(val):
    """Try multiple date formats; return NaT on failure."""
    if pd.isna(val):
        return pd.NaT
    formats = [
        "%Y-%m-%d", "%m/%d/%Y", "%d-%m-%Y", "%d/%m/%Y",
        "%Y/%m/%d", "%B %d, %Y", "%b %d, %Y",
    ]
    s = str(val).strip()
    for fmt in formats:
        try:
            return pd.to_datetime(s, format=fmt)
        except ValueError:
            continue
    # Last resort: pandas inference
    try:
        return pd.to_datetime(s, dayfirst=False)
    except Exception:
        return pd.NaT


def clean_price(val):
    """Strip currency symbols, convert to float."""
    if pd.isna(val):
        return np.nan
    s = str(val).replace("$", "").replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return np.nan


def fix_discount(val):
    """Normalize discount: if > 1 assume it's a percentage (divide by 100)."""
    if pd.isna(val):
        return np.nan
    v = float(val)
    if v > 1:
        v = v / 100
    return round(v, 4)


# ── E X T R A C T ────────────────────────────────────────────────────────────

def extract(path: Path) -> tuple[pd.DataFrame, dict]:
    log("EXTRACT", f"Reading {path.name}")
    df = pd.read_csv(path, dtype=str)  # read everything as string first
    log("EXTRACT", f"Loaded raw data", None, None)
    print(f"[EXTRACT]   Rows: {len(df)}  |  Columns: {list(df.columns)}")

    quality = {
        "raw_rows": len(df),
        "raw_nulls": int(df.isnull().sum().sum()),
    }
    return df, quality


# ── T R A N S F O R M ────────────────────────────────────────────────────────

def transform(df: pd.DataFrame, quality: dict) -> tuple[pd.DataFrame, dict]:
    n0 = len(df)

    # ── 1. Fix types ──────────────────────────────────────────────────────────
    log("TRANSFORM", "Fixing column types")
    df["price"] = df["price"].apply(clean_price)
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")
    df["discount"] = pd.to_numeric(df["discount"], errors="coerce").apply(
        lambda v: fix_discount(v) if pd.notna(v) else np.nan
    )

    # ── 2. Fix dates ──────────────────────────────────────────────────────────
    log("TRANSFORM", "Parsing mixed date formats")
    df["date"] = df["date"].apply(parse_date)
    bad_dates = df["date"].isna().sum()
    log("TRANSFORM", f"Unparseable dates set to NaT: {bad_dates}")

    # ── 3. Remove exact duplicates ────────────────────────────────────────────
    n_before = len(df)
    df = df.drop_duplicates().copy()
    log("TRANSFORM", "Removed duplicates", n_before, len(df))
    quality["duplicates_removed"] = n_before - len(df)

    # ── 4. Impute nulls ───────────────────────────────────────────────────────
    log("TRANSFORM", "Imputing nulls")
    null_counts_before = df.isnull().sum()

    # numeric: fill with median
    for col in ["price", "quantity", "discount"]:
        med = df[col].median()
        filled = df[col].isna().sum()
        df[col] = df[col].fillna(med)
        log("TRANSFORM", f"  {col}: filled {filled} nulls with median={med:.4f}")

    # quantity must be integer after imputation
    df["quantity"] = df["quantity"].round().astype(int)

    # categorical: fill with mode
    for col in ["product", "region", "category", "customer_id"]:
        mode_val = df[col].mode(dropna=True)
        if not mode_val.empty:
            filled = df[col].isna().sum()
            df[col] = df[col].fillna(mode_val.iloc[0])
            if filled:
                log("TRANSFORM", f"  {col}: filled {filled} nulls with mode='{mode_val.iloc[0]}'")

    # drop rows where date is still NaT (unparseable)
    n_before = len(df)
    df = df.dropna(subset=["date"])
    quality["bad_date_rows_removed"] = n_before - len(df)
    log("TRANSFORM", "Dropped rows with unparseable date", n_before, len(df))

    quality["nulls_imputed"] = int(null_counts_before.sum())

    # ── 5. Clamp discount to [0, 1] ───────────────────────────────────────────
    n_before = len(df)
    invalid_disc = (df["discount"] < 0) | (df["discount"] > 1)
    quality["invalid_discount_rows"] = int(invalid_disc.sum())
    df = df[~invalid_disc]
    log("TRANSFORM", "Removed rows with discount outside [0,1]", n_before, len(df))

    # ── 6. Derive revenue ─────────────────────────────────────────────────────
    log("TRANSFORM", "Calculating revenue = quantity × price × (1 - discount)")
    df["revenue"] = (df["quantity"] * df["price"] * (1 - df["discount"])).round(2)

    # ── 7. Validate revenue ───────────────────────────────────────────────────
    n_before = len(df)
    df = df[df["revenue"] >= 0]
    quality["negative_revenue_removed"] = n_before - len(df)
    log("TRANSFORM", "Removed rows with negative revenue", n_before, len(df))

    # ── 8. Final formatting ───────────────────────────────────────────────────
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    df["price"] = df["price"].round(2)
    df = df.sort_values("date").reset_index(drop=True)

    quality["clean_rows"] = len(df)
    log("TRANSFORM", f"Transform complete. Final rows: {len(df)}")
    return df, quality


# ── L O A D ──────────────────────────────────────────────────────────────────

def load(df: pd.DataFrame, quality: dict):
    # ── Clean CSV ─────────────────────────────────────────────────────────────
    CLEAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CLEAN_PATH, index=False)
    log("LOAD", f"Clean CSV → {CLEAN_PATH}")

    # ── Aggregations ──────────────────────────────────────────────────────────
    df["date_dt"] = pd.to_datetime(df["date"])
    df["month"] = df["date_dt"].dt.to_period("M").astype(str)

    by_product = (
        df.groupby("product")
        .agg(orders=("order_id", "count"), total_revenue=("revenue", "sum"), avg_price=("price", "mean"))
        .round(2)
        .sort_values("total_revenue", ascending=False)
        .reset_index()
    )

    by_month = (
        df.groupby("month")
        .agg(orders=("order_id", "count"), total_revenue=("revenue", "sum"))
        .round(2)
        .reset_index()
    )

    overview = pd.DataFrame([{
        "Total Orders": len(df),
        "Total Revenue": round(df["revenue"].sum(), 2),
        "Avg Order Value": round(df["revenue"].mean(), 2),
        "Unique Customers": df["customer_id"].nunique(),
        "Unique Products": df["product"].nunique(),
        "Date Range Start": df["date"].min(),
        "Date Range End": df["date"].max(),
    }]).T.reset_index()
    overview.columns = ["Metric", "Value"]

    dq = pd.DataFrame([
        {"Check": "Raw rows ingested",        "Count": quality.get("raw_rows", 0)},
        {"Check": "Duplicate rows removed",   "Count": quality.get("duplicates_removed", 0)},
        {"Check": "Nulls imputed",            "Count": quality.get("nulls_imputed", 0)},
        {"Check": "Bad date rows removed",    "Count": quality.get("bad_date_rows_removed", 0)},
        {"Check": "Invalid discount removed", "Count": quality.get("invalid_discount_rows", 0)},
        {"Check": "Negative revenue removed", "Count": quality.get("negative_revenue_removed", 0)},
        {"Check": "Clean rows output",        "Count": quality.get("clean_rows", 0)},
    ])

    # ── Excel ─────────────────────────────────────────────────────────────────
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(REPORT_PATH, engine="openpyxl") as writer:
        overview.to_excel(writer, sheet_name="Overview", index=False)
        by_product.to_excel(writer, sheet_name="By Product", index=False)
        by_month.to_excel(writer, sheet_name="By Month", index=False)
        dq.to_excel(writer, sheet_name="Data Quality Report", index=False)

    log("LOAD", f"Excel report → {REPORT_PATH}")
    log("LOAD", f"Sheets: Overview, By Product, By Month, Data Quality Report")

    # ── Console summary ───────────────────────────────────────────────────────
    print("\n" + "=" * 55)
    print("  PIPELINE SUMMARY")
    print("=" * 55)
    for _, row in overview.iterrows():
        print(f"  {row['Metric']:<25} {row['Value']}")
    print()
    print("  TOP 5 PRODUCTS BY REVENUE:")
    for _, row in by_product.head(5).iterrows():
        print(f"  {row['product']:<14} ${row['total_revenue']:>10,.2f}  ({row['orders']} orders)")
    print()
    print("  DATA QUALITY:")
    for _, row in dq.iterrows():
        print(f"  {row['Check']:<32} {row['Count']}")
    print("=" * 55)


# ── main ─────────────────────────────────────────────────────────────────────

def main():
    print("\n" + "=" * 55)
    print("  ETL PIPELINE START")
    print("=" * 55 + "\n")

    df, quality = extract(RAW_PATH)
    print()
    df, quality = transform(df, quality)
    print()
    load(df, quality)
    print("\nDone.\n")


if __name__ == "__main__":
    main()
