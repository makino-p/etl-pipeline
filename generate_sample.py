"""
Generate messy sample sales data for ETL pipeline demo.
Produces data/raw/sales_raw.csv with intentional quality issues.
"""

import random
import numpy as np
import pandas as pd
from pathlib import Path

random.seed(42)
np.random.seed(42)

PRODUCTS = ["Laptop", "Monitor", "Keyboard", "Mouse", "Headset", "Webcam", "Desk Chair", "USB Hub"]
CATEGORIES = {
    "Laptop": "Computing", "Monitor": "Display", "Keyboard": "Peripherals",
    "Mouse": "Peripherals", "Headset": "Audio", "Webcam": "Video",
    "Desk Chair": "Furniture", "USB Hub": "Peripherals",
}
REGIONS = ["North", "South", "East", "West", "Central"]
BASE_PRICES = {
    "Laptop": 999.0, "Monitor": 349.0, "Keyboard": 79.0, "Mouse": 45.0,
    "Headset": 129.0, "Webcam": 89.0, "Desk Chair": 299.0, "USB Hub": 35.0,
}

DATE_FORMATS = [
    lambda d: d.strftime("%Y-%m-%d"),        # 2023-06-15  (correct ISO)
    lambda d: d.strftime("%m/%d/%Y"),         # 06/15/2023
    lambda d: d.strftime("%d-%m-%Y"),         # 15-06-2023
    lambda d: d.strftime("%B %d, %Y"),        # June 15, 2023
    lambda d: d.strftime("%d/%m/%Y"),         # 15/06/2023
    lambda d: d.strftime("%Y/%m/%d"),         # 2023/06/15
]

def random_date():
    start = pd.Timestamp("2023-01-01")
    end = pd.Timestamp("2023-12-31")
    delta = (end - start).days
    return start + pd.Timedelta(days=random.randint(0, delta))

def make_row(order_id):
    product = random.choice(PRODUCTS)
    date = random_date()
    fmt = random.choice(DATE_FORMATS)
    price = BASE_PRICES[product] * random.uniform(0.85, 1.15)
    quantity = random.randint(1, 20)
    discount = round(random.uniform(0, 0.35), 2)
    return {
        "order_id": f"ORD-{order_id:04d}",
        "date": fmt(date),
        "product": product,
        "category": CATEGORIES[product],
        "quantity": quantity,
        "price": price,
        "discount": discount,
        "customer_id": f"CUST-{random.randint(1, 150):03d}",
        "region": random.choice(REGIONS),
    }

def introduce_issues(df):
    n = len(df)
    idx = df.index.tolist()

    # Mixed price formats: some as "$999.00" strings
    df["price"] = df["price"].astype(object)
    price_str_idx = random.sample(idx, k=40)
    df.loc[price_str_idx, "price"] = df.loc[price_str_idx, "price"].apply(
        lambda v: f"${float(v):.2f}"
    )

    # Quantity as float with .0 noise
    df["quantity"] = df["quantity"].astype(object)
    qty_float_idx = random.sample(idx, k=60)
    df.loc[qty_float_idx, "quantity"] = df.loc[qty_float_idx, "quantity"].apply(
        lambda v: float(v) + random.choice([0.0, 0.1])
    )

    # Discount entered as percentage (50 instead of 0.50)
    disc_pct_idx = random.sample(idx, k=30)
    df.loc[disc_pct_idx, "discount"] = df.loc[disc_pct_idx, "discount"] * 100

    # Nulls
    for col, k in [("price", 20), ("quantity", 15), ("discount", 25), ("product", 10), ("region", 12)]:
        null_idx = random.sample(idx, k=k)
        df.loc[null_idx, col] = np.nan

    # Duplicate rows (~50)
    dup_rows = df.sample(n=50, random_state=7)
    df = pd.concat([df, dup_rows], ignore_index=True)

    # Negative discount (data entry error)
    neg_idx = random.sample(list(df.index), k=8)
    df.loc[neg_idx, "discount"] = df.loc[neg_idx, "discount"].apply(
        lambda v: -abs(float(v)) if pd.notna(v) else -0.1
    )

    return df.sample(frac=1, random_state=99).reset_index(drop=True)  # shuffle


def main():
    rows = [make_row(i) for i in range(1, 501)]
    df = pd.DataFrame(rows)
    df = introduce_issues(df)

    out = Path(__file__).parent / "data" / "raw" / "sales_raw.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    print(f"Generated {len(df)} rows → {out}")


if __name__ == "__main__":
    main()
