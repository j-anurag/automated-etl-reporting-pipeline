"""
transform.py — Clean and enrich validated transaction data.

Steps:
  1. Parse and normalise dates
  2. Compute derived financial columns (gross/net revenue, profit)
  3. Classify discount tiers
  4. Add date dimension columns
  5. Separate dim tables from fact table for loading
"""

import logging
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

PROCESSED_DIR = Path(__file__).parent.parent / "data" / "processed"


# ---------------------------------------------------------------------------
# Date dimension builder
# ---------------------------------------------------------------------------

def build_date_dimension(
    start_date: date,
    end_date: date,
) -> pd.DataFrame:
    """Build a complete date dimension table for the given range."""
    rows = []
    current = start_date
    while current <= end_date:
        rows.append({
            "date_id":       int(current.strftime("%Y%m%d")),
            "full_date":     current,
            "year":          current.year,
            "quarter":       (current.month - 1) // 3 + 1,
            "quarter_label": f"Q{(current.month - 1) // 3 + 1} {current.year}",
            "month":         current.month,
            "month_name":    current.strftime("%B"),
            "month_label":   current.strftime("%Y-%m"),
            "week_of_year":  int(current.strftime("%W")),
            "day_of_week":   current.weekday(),
            "is_weekend":    current.weekday() >= 5,
            "is_month_start": current.day == 1,
            "is_month_end":  (current + timedelta(days=1)).month != current.month,
            "is_quarter_end": current.month in (3, 6, 9, 12)
                              and (current + timedelta(days=1)).month != current.month,
        })
        current += timedelta(days=1)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Transformation pipeline
# ---------------------------------------------------------------------------

def transform(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """
    Transform validated transactions into dimension and fact tables.

    Args:
        df: Validated raw transactions DataFrame.

    Returns:
        Dict with keys: 'dim_product', 'dim_customer', 'dim_date', 'fact_transactions'
    """
    logger.info("Transforming %d rows…", len(df))

    df = df.copy()

    # ── 1. Normalise dates ────────────────────────────────────────────────
    df["invoice_date"] = pd.to_datetime(df["invoice_date"])
    df["date_id"] = df["invoice_date"].dt.strftime("%Y%m%d").astype(int)

    # ── 2. Financial columns ──────────────────────────────────────────────
    df["gross_revenue"] = (df["quantity"] * df["unit_price"]).round(2)
    df["discount_amount"] = (
        df["quantity"] * df["unit_price"] * df["discount_pct"] / 100
    ).round(2)
    df["net_revenue"] = (
        df["quantity"] * df["unit_price"] * (1 - df["discount_pct"] / 100)
    ).round(2)

    # ── 3. Discount tier ─────────────────────────────────────────────────
    df["discount_tier"] = pd.cut(
        df["discount_pct"],
        bins=[-1, 0, 5, 10, 100],
        labels=["No Discount", "Low (1-5%)", "Mid (6-10%)", "High (>10%)"],
    )

    # ── 4. Build dim_product ──────────────────────────────────────────────
    dim_product = (
        df[["product_code", "product_name", "category", "sub_category"]]
        .drop_duplicates(subset=["product_code"])
        .reset_index(drop=True)
    )
    # Merge unit_cost if available in raw data
    if "unit_cost" in df.columns:
        dim_product = dim_product.merge(
            df[["product_code", "unit_cost"]].drop_duplicates("product_code"),
            on="product_code", how="left",
        )

    # ── 5. Build dim_customer ─────────────────────────────────────────────
    dim_customer = (
        df[["customer_code", "customer_name", "segment", "region", "city"]]
        .drop_duplicates(subset=["customer_code"])
        .reset_index(drop=True)
    )
    dim_customer["country"] = "India"

    # ── 6. Build dim_date ─────────────────────────────────────────────────
    date_min = df["invoice_date"].min().date()
    date_max = df["invoice_date"].max().date()
    dim_date = build_date_dimension(date_min, date_max)

    # ── 7. Build fact_transactions ────────────────────────────────────────
    fact_cols = [
        "invoice_id", "invoice_date", "date_id",
        "product_code", "customer_code",
        "quantity", "unit_price", "discount_pct",
        "gross_revenue", "discount_amount", "net_revenue",
        "is_return",
    ]
    fact = df[fact_cols].copy()

    logger.info(
        "Transformed → products: %d | customers: %d | dates: %d | transactions: %d",
        len(dim_product), len(dim_customer), len(dim_date), len(fact),
    )

    return {
        "dim_product":     dim_product,
        "dim_customer":    dim_customer,
        "dim_date":        dim_date,
        "fact_transactions": fact,
    }


def save_processed(tables: dict[str, pd.DataFrame]) -> None:
    """Save all transformed tables as CSV to data/processed/."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        path = PROCESSED_DIR / f"{name}.csv"
        df.to_csv(path, index=False)
        logger.info("Saved processed/%s.csv  (%d rows)", name, len(df))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    from pipeline.generate import generate_and_save
    from pipeline.validate import validate
    import pandas as pd

    path    = generate_and_save()
    raw     = pd.read_csv(path)
    cleaned, rep = validate(raw)
    tables  = transform(cleaned)
    save_processed(tables)
    print("\n✅  Transform complete")
    for name, df in tables.items():
        print(f"   {name}: {len(df):,} rows")
